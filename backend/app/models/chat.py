from  typing import Any, Dict, List, Optional
# pyrefly: ignore [missing-import]
from pydantic import BaseModel, Field, field_validator

class UIAction(BaseModel):
    type: str
    payload: Dict[str, Any]

class ChatRequest(BaseModel):
    message: str
    current_page: str = Field("inicio", max_length=50)

    @field_validator("message", "current_page")
    @classmethod
    def _sin_sustitutos_sueltos(cls, v: str) -> str:
        # JSON admite "\ud800" suelto, pero no existe en UTF-8: reventaba al responder.
        try:
            v.encode("utf-8")
        except UnicodeEncodeError:
            raise ValueError("texto con caracteres inválidos") from None
        return v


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
