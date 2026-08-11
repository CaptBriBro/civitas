import sys
import json
import click
from tabulate import tabulate
from civitas_client.config import ClientConfig
from civitas_client.raw.public import RawPublicClient
from civitas_client.raw.private import RawPrivateClient
from civitas_client.advanced.workflows import AdvancedWorkflows
from civitas_client.exceptions import CivitasClientError

@click.group()
def cli():
    """Civitas CLI — Strumento da riga di comando per interagire con la piattaforma Civitas."""
    pass

# --- CONFIG COMMAND ---
@cli.command("config")
@click.option("--base-url", help="URL base del backend Civitas (es. http://localhost:8030/api/v1)")
@click.option("--api-key", help="API Key personale (prefisso li_live_...)")
def config_cmd(base_url, api_key):
    """Configura e salva le credenziali ed il server Civitas in ~/.civitas/config.json."""
    cfg = ClientConfig()
    if base_url:
        cfg.base_url = base_url
    if api_key:
        cfg.api_key = api_key
    cfg.save()
    click.echo(click.style(f"✓ Configurazione salvata in ~/.civitas/config.json", fg="green"))
    click.echo(f"  Base URL: {cfg.base_url}")
    click.echo(f"  API Key:  {cfg.api_key[:12] if cfg.api_key else 'Nessuna'}")

# --- SEARCH KB COMMAND ---
@cli.command("search")
@click.argument("query")
@click.option("--type", "type_filter", help="Filtra per tipo oggetto (es. CONCEPT, LEGAL_RULE)")
def search_cmd(query, type_filter):
    """Cerca oggetti nella Knowledge Base di Civitas."""
    pub = RawPublicClient()
    try:
        res = pub.search(query, type_filter=type_filter)
        results = res.get("results", [])
        if not results:
            click.echo("Nessun risultato trovato.")
            return

        table = [[r.get("public_id"), r.get("object_type"), r.get("name"), f"v{r.get('version', 1)}"] for r in results]
        click.echo(tabulate(table, headers=["Public ID", "Tipo", "Nome / Titolo", "Versione"], tablefmt="grid"))
    except CivitasClientError as e:
        click.echo(click.style(f"Errore: {e}", fg="red"), err=True)

# --- GET OBJECT COMMAND ---
@cli.command("get")
@click.argument("object_id")
def get_cmd(object_id):
    """Ottiene la versione corrente e la struttura di un oggetto giuridico."""
    pub = RawPublicClient()
    try:
        res = pub.get_object(object_id)
        obj = res.get("legal_object", {})
        ver = res.get("version", {})
        click.echo(click.style(f"=== {obj.get('public_id')} ({obj.get('object_type')}) ===", fg="cyan", bold=True))
        click.echo(f"Versione Corrente: v{ver.get('version')}")
        click.echo(f"Content Hash:      {ver.get('content_hash')}")
        click.echo("\n--- Struttura Dati ---")
        click.echo(json.dumps(ver.get("data", {}), indent=2, ensure_ascii=False))
    except CivitasClientError as e:
        click.echo(click.style(f"Errore: {e}", fg="red"), err=True)

# --- SUBMIT CONTRIBUTION COMMAND ---
@cli.command("submit")
@click.option("--target-type", required=True, help="Tipo oggetto (LEGAL_RULE, FACT_PATTERN, CONCEPT, etc.)")
@click.option("--target-id", help="ID oggetto target per modifiche ad oggetto esistente")
@click.option("--operation", type=click.Choice(["UPDATE", "CREATE", "DELETE"]), default="UPDATE")
@click.option("--patch-file", required=True, type=click.Path(exists=True), help="File JSON contenente l'array RFC 6902 Patch")
@click.option("--reason", required=True, help="Spiegazione e motivazione normativo-giuridica")
def submit_cmd(target_type, target_id, operation, patch_file, reason):
    """Invia un nuovo contributo a Civitas usando un file di patch JSON."""
    priv = RawPrivateClient()
    try:
        with open(patch_file, "r", encoding="utf-8") as f:
            patch = json.load(f)

        res = priv.submit_contribution(
            target_type=target_type,
            target_id=target_id,
            operation=operation,
            patch=patch,
            reason=reason
        )
        click.echo(click.style("✓ Contributo inviato con successo!", fg="green", bold=True))
        click.echo(f"  Contribution ID: {res.get('contribution_id')}")
        click.echo(f"  Proposal ID:     {res.get('proposal_id')}")
        click.echo(f"  Fingerprint:     {res.get('fingerprint')}")
        click.echo(f"  Supporters:      {res.get('supporters')}")
    except Exception as e:
        click.echo(click.style(f"Errore durante l'invio: {e}", fg="red"), err=True)

# --- LIST PROPOSALS COMMAND ---
@cli.command("proposals")
@click.option("--status", "status_filter", help="Filtra per stato proposta (es. PENDING_REVIEW, APPROVED)")
def proposals_cmd(status_filter):
    """Elenca le proposte di modifica correnti."""
    priv = RawPrivateClient()
    try:
        res = priv.list_proposals(status_filter=status_filter)
        items = res.get("items", [])
        if not items:
            click.echo("Nessuna proposta trovata.")
            return

        table = [[p.get("id")[:8], p.get("target_type"), p.get("target_id") or "-", p.get("status"), p.get("ai_review_status")] for p in items]
        click.echo(tabulate(table, headers=["ID Proposta", "Target", "Object ID", "Stato", "AI Status"], tablefmt="grid"))
    except CivitasClientError as e:
        click.echo(click.style(f"Errore: {e}", fg="red"), err=True)

# --- REVIEW COMMAND ---
@cli.command("review")
@click.argument("proposal_id")
@click.option("--decision", type=click.Choice(["APPROVE", "REJECT"]), required=True, help="Decisione del reviewer")
@click.option("--reason", required=True, help="Motivazione formale della decisione")
def review_cmd(proposal_id, decision, reason):
    """Sottomette la decisione di revisione per una proposta (Riservato ai Reviewer)."""
    priv = RawPrivateClient()
    try:
        res = priv.submit_review(proposal_id, decision, reason)
        click.echo(click.style(f"✓ Decisione [{decision}] registrata con successo per la proposta #{proposal_id[:8]}", fg="green"))
    except CivitasClientError as e:
        click.echo(click.style(f"Errore durante la revisione: {e}", fg="red"), err=True)

# --- COVERAGE COMMAND ---
@cli.command("coverage")
@click.option("--act", "act_id", help="Filtra per specifico codice normativo (es. ACT-CODICE-CIVILE)")
def coverage_cmd(act_id):
    """Mostra la copertura degli articoli e rileva quali mancano per ogni codice normativo."""
    pub = RawPublicClient()
    try:
        res = pub.get_coverage(act_id=act_id)
        coverage = res.get("coverage", [])
        if not coverage:
            click.echo("Nessun codice normativo trovato.")
            return

        table = []
        for c in coverage:
            table.append([
                c.get("public_id"),
                c.get("act_name"),
                f"{c.get('present_count')}/{c.get('total_expected')}",
                c.get("missing_count"),
                f"{c.get('coverage_pct')}%",
                ", ".join(c.get("missing_ranges", [])[:3])
            ])

        click.echo(tabulate(table, headers=["Public ID", "Codice / Fonte", "Articoli Presenti", "Mancanti", "Copertura", "Range Mancanti (Sample)"], tablefmt="grid"))
    except CivitasClientError as e:
        click.echo(click.style(f"Errore: {e}", fg="red"), err=True)

# --- PROPOSE BATCH ARTICLES COMMAND ---
@cli.command("propose-articles")
@click.option("--act", "act_id", required=True, help="ID o Public ID del codice (es. ACT-CODICE-CIVILE)")
@click.option("--file", "articles_file", required=True, type=click.Path(exists=True), help="File JSON con la lista di articoli scaricati in locale")
@click.option("--reason", required=True, help="Motivazione dell'importazione dei nuovi articoli")
def propose_articles_cmd(act_id, articles_file, reason):
    """Propone in batch una lista di articoli scaricati in locale per un codice normativo."""
    priv = RawPrivateClient()
    try:
        with open(articles_file, "r", encoding="utf-8") as f:
            data = json.load(f)

        articles = data.get("articles") if isinstance(data, dict) else data
        if not isinstance(articles, list):
            raise ValueError("Il file deve contenere una lista di articoli o un oggetto {'articles': [...]}")

        res = priv.propose_batch_articles(act_id=act_id, articles=articles, reason=reason)
        click.echo(click.style(f"✓ {res.get('message')}", fg="green", bold=True))
        click.echo(f"  Articoli inviati: {res.get('total_submitted')}")
    except Exception as e:
        click.echo(click.style(f"Errore durante l'invio batch: {e}", fg="red"), err=True)

# --- PROMPTS COMMAND ---
@cli.command("prompts")
@click.option("--key", help="Filtra o mostra il dettaglio per una specifica chiave di prompt")
@click.option("--show-text", is_flag=True, help="Mostra il testo completo del prompt")
def prompts_cmd(key, show_text):
    """Visualizza i prompt di sistema scaricati dal server Civitas in uso dagli assistenti AI."""
    pub = RawPublicClient()
    try:
        if key:
            p = pub.get_system_prompt(key)
            click.echo(click.style(f"Prompt: {p.get('name')} ({p.get('key')})", fg="cyan", bold=True))
            click.echo(f"Versione: {p.get('version')} | Hash: {p.get('hash')[:12]}")
            click.echo(f"Descrizione: {p.get('description')}")
            click.echo("\n--- Testo del Prompt di Sistema (Server) ---")
            click.echo(p.get("template", ""))
        else:
            res = pub.get_system_prompts()
            prompts = res.get("prompts", [])
            table = []
            for p in prompts:
                tmpl = p.get("template", "")
                table.append([
                    p.get("key"),
                    p.get("name"),
                    p.get("version"),
                    p.get("hash")[:10],
                    tmpl[:60] + ("..." if len(tmpl) > 60 else "")
                ])
            click.echo(tabulate(table, headers=["Key", "Nome Prompt", "Versione", "Hash SHA-256", "Anteprima Testo"], tablefmt="grid"))
    except CivitasClientError as e:
        click.echo(click.style(f"Errore durante il recupero dei prompt: {e}", fg="red"), err=True)

# --- SCORE & REPUTATION COMMAND ---
@cli.command("score")
def score_cmd():
    """Visualizza il tuo punteggio CMP, il livello Tier e la barra di avanzamento."""
    priv = RawPrivateClient()
    try:
        rep = priv.get_my_reputation()
        tier = rep.get("tier", {})
        next_t = rep.get("next_tier")
        pct = rep.get("progress_pct", 0)

        bar_len = 20
        filled = int(round(bar_len * (pct / 100)))
        bar_str = "[" + "=" * filled + " " * (bar_len - filled) + "]"

        click.echo(click.style("=== Profilo Reputazione Contributore Civitas ===", fg="yellow", bold=True))
        click.echo(f"Livello Attuale:  {click.style(tier.get('name', 'N/A'), fg='cyan', bold=True)} ({tier.get('id', '')})")
        click.echo(f"Punteggio CMP:    {click.style(str(rep.get('cmp_total', 0)) + ' CMP', fg='green', bold=True)}")
        click.echo(f"Avanzamento:      {bar_str} {pct}%")
        if next_t:
            click.echo(f"Prossimo Livello: {next_t.get('name')} ({next_t.get('min_cmp')} CMP)")
        click.echo(f"Statistiche:      Approvati: {rep.get('approved_count')} / Inviati: {rep.get('submitted_count')} (Tasso: {rep.get('acceptance_rate')}%)")
    except CivitasClientError as e:
        click.echo(click.style(f"Errore durante il recupero della reputazione: {e}", fg="red"), err=True)

# --- LEADERBOARD COMMAND ---
@cli.command("leaderboard")
@click.option("--limit", default=20, help="Numero di posizioni da visualizzare")
def leaderboard_cmd(limit):
    """Mostra la classifica pubblica dei migliori contributori della piattaforma."""
    pub = RawPublicClient()
    try:
        res = pub.get_leaderboard(limit=limit)
        items = res.get("leaderboard", [])
        if not items:
            click.echo("Nessun contributore in classifica.")
            return

        table = []
        for i in items:
            table.append([
                f"#{i.get('rank')}",
                i.get("name"),
                i.get("role"),
                f"{i.get('cmp_total')} CMP",
                i.get("tier_name"),
                f"{i.get('approved_count')}/{i.get('submitted_count')}"
            ])

        click.echo(tabulate(table, headers=["Pos", "Nome Utente", "Ruolo", "Punteggio CMP", "Livello Tier", "Approvati/Inviati"], tablefmt="grid"))
    except CivitasClientError as e:
        click.echo(click.style(f"Errore durante il recupero della classifica: {e}", fg="red"), err=True)

# --- REVOKE APPROVAL COMMAND ---
@cli.command("revoke")
@click.option("--proposal", "proposal_id", required=True, help="ID della proposta di cui annullare l'approvazione")
@click.option("--reason", default="Approvazione annullata e segnalata come errore", help="Motivazione dell'annullamento/errore")
def revoke_cmd(proposal_id, reason):
    """Annulla l'approvazione di una proposta e decurta i punti al contributore."""
    priv = RawPrivateClient()
    try:
        res = priv.revoke_proposal_approval(proposal_id=proposal_id, reason=reason)
        click.echo(click.style("✓ Approvazione proposta annullata con successo!", fg="yellow", bold=True))
        click.echo(f"  Proposal ID:      {res.get('proposal_id')}")
        click.echo(f"  Nuovo Stato:      {res.get('status')}")
        click.echo(f"  Stato Precedente: {res.get('previous_status')}")
        for d in res.get("deductions", []):
            click.echo(click.style(f"  Punti Decurtati:  -{d.get('cmp_deducted')} CMP (Bonus Approvazione: -{d.get('approval_pts_removed')}, Penalità Errore: -{d.get('penalty_pts_applied')})", fg="red", bold=True))
    except CivitasClientError as e:
        click.echo(click.style(f"Errore durante l'annullamento dell'approvazione: {e}", fg="red"), err=True)

if __name__ == "__main__":
    cli()




