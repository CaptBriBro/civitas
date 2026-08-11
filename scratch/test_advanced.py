from civitas_client.advanced.workflows import AdvancedWorkflows
from civitas_client.advanced.assistant import CivitasAssistant, AssistantConfig

assistant = CivitasAssistant(AssistantConfig(provider="ollama", model_name="llama3"))
workflows = AdvancedWorkflows(assistant=assistant)

print("--- Testing Auto Draft Workflow ---")
legal_text = "Il debitore che non esegue esattamente la prestazione dovuta è tenuto al risarcimento del danno, se non prova che l'inadempimento è derivato da causa a lui non imputabile."

res = workflows.auto_draft_and_submit(
    legal_text=legal_text,
    target_type="LEGAL_RULE",
    target_id="LR-ART-2043",
    reason="Test automatizzato assistente AI da civitas_client per Art 1218"
)
print("Auto Draft Result:", res)
