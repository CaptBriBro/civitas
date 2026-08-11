from civitas_client.advanced.workflows import AdvancedWorkflows
from civitas_client.advanced.assistant import CivitasAssistant, AssistantConfig
from civitas_client.raw.private import RawPrivateClient

priv = RawPrivateClient()
assistant = CivitasAssistant(AssistantConfig(provider="ollama", model_name="llama3"))
workflows = AdvancedWorkflows(private_client=priv, assistant=assistant)

print("=== TEST 1: Proposal using Default Server System Prompt ===")
res1 = workflows.auto_draft_and_submit(
    legal_text="Il possessore di buona fede fa suoi i frutti naturali separati fino al giorno della domanda giudiziale.",
    target_type="LEGAL_RULE",
    target_id="LR-ART-2043",
    reason="Bozza assistita con prompt di default del server"
)
print("RESULT 1:", res1)

print("\n=== TEST 2: Proposal using Custom Overridden System Prompt ===")
custom_prompt = (
    "Sei un giurista accademico ultra-rigoroso. Estrai condizioni, fattispecie ed effetti con massima precisione analitica."
)
res2 = workflows.auto_draft_and_submit(
    legal_text="Chi possiede in buona fede un bene immobile ne acquista la proprietà per usucapione in dieci anni.",
    target_type="LEGAL_RULE",
    target_id="LR-ART-2043",
    reason="Bozza assistita con prompt personalizzato dell'utente",
    custom_prompt_text=custom_prompt
)
print("RESULT 2:", res2)

contribs1 = priv._request("GET", f"/proposals/{res1['proposal_id']}/contributions")
print("\nPROPOSAL 1 CONTRIBUTIONS & PROMPT METADATA:")
for c in contribs1:
    print(" - REASON WITH PROMPT META:", repr(c.get("reason")))

contribs2 = priv._request("GET", f"/proposals/{res2['proposal_id']}/contributions")
print("\nPROPOSAL 2 CONTRIBUTIONS & PROMPT METADATA:")
for c in contribs2:
    print(" - REASON WITH PROMPT META:", repr(c.get("reason")))
