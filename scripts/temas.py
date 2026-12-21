"""Temas por palabras clave para las votaciones desde 2013 (sin codificación de Voeten). Lo usan 06b y 09."""
import re

TOPIC_RULES = {
    "Medio Oriente": r"palestin|israel|middle east|jerusalem|golan|unrwa|occupied (arab|syrian)|arab-israeli",
    "Armas nucleares": r"nuclear|atomic|non-proliferation|test-ban|radiolog",
    "Desarme": r"disarm|arms\b|weapon|missile|landmine|anti-personnel|cluster munition|small arms|conventional arms",
    "Derechos humanos": r"human rights|racism|racial|torture|death penalty|rights of (the child|indigenous|persons|women)|discriminat|enforced disappearance|freedom of (religion|expression)",
    "Colonialismo": r"self-determination|colonial|non-self-governing|decoloni|western sahara|apartheid|falkland|malvinas|mayotte",
    "Desarrollo económico": r"economic|development|trade\b|financing for development|financial (system|crisis|institutions)|debt|poverty|sustainable|globali[sz]ation|commodit|food|energy|industrial",
}


def topics_of_text(text):
    """Temas (separados por ;) que coinciden con el texto (título, tema de agenda y materias)."""
    text = str(text).lower()
    return ";".join(t for t, rx in TOPIC_RULES.items() if re.search(rx, text))
