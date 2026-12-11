from  typing import Any, Dict, List, Optional
# pyrefly: ignore [missing-import]
from pydantic import BaseModel

class UIAction(BaseModel):
    type: str
    payload: Dict[str, Any]

class ChatRequest(BaseModel):
    message: str
    current_page: str = "inicio"


class DecisionTrace(BaseModel):
    """Cómo resolvió MuadDib una cláusula. Solo se llena con EXPONER_TRAZA_MUADDIB=true (demo pública)."""
    nivel: int
    intencion: Optional[str] = None
    confianza: float
    clausula: str = ""
    motivos_escalada: List[str] = []
    candidato_descartado: Optional[str] = None


class ChatResponse(BaseModel):
    reply: str
    ai_actions: List[UIAction] = []
    trace: List[DecisionTrace] = []
