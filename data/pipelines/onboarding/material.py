"""Material oficial: única fuente del agente. Se indexa por secciones para poder citarlas."""

from __future__ import annotations

import json
import math
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

from data.pipelines.onboarding.stages import DEPARTMENTS, POSITIONS, Stage

MATERIAL_DIR = Path(__file__).resolve().parents[2] / "onboarding_material"
MIN_COVERAGE = 0.6
_STOP = set("a al ante antes aqui como con cual cuales cuando cuanto cuantos cuanta cuantas de del desde donde dos el ella en entre es esta este esto "
            "hay hace hacer la las le les lo los mas me mi mis muy no nos nuestra nuestro o para pero por porque puede puedo que quien quienes se ser "
            "si sin sobre son su sus te tengo tiene tu tus un una uno y ya nexova empresa debo hago".split())


@dataclass(frozen=True)
class Section:
    document: str
    title: str
    heading: str
    text: str

    @property
    def ref(self) -> str:
        return f"{self.title} › {self.heading}"


def _stems(text: str) -> list[str]:
    plain = "".join(c for c in unicodedata.normalize("NFD", text.lower()) if unicodedata.category(c) != "Mn")
    return [word[:4] for word in re.findall(r"[a-z0-9]+", plain) if word not in _STOP and (len(word) > 2 or word.isdigit())]


class Material:
    def __init__(self, directory: Path = MATERIAL_DIR) -> None:
        self.sections: dict[str, list[Section]] = {}
        for path in sorted(directory.glob("*.md")):
            title, *blocks = re.split(r"^## ", path.read_text(encoding="utf-8"), flags=re.M)
            name = title.strip().removeprefix("# ")
            self.sections[path.stem] = [
                Section(path.stem, name, heading.strip(), body.strip()) for heading, _, body in (block.partition("\n") for block in blocks)]
        self._questions = json.loads((directory / "questions.json").read_text(encoding="utf-8"))

    def for_stage(self, stage: Stage, position: str, department: str) -> list[Section]:
        """Contenido de la etapa adaptado al puesto y al departamento."""
        document = POSITIONS[position] if stage.document == "funcion" else stage.document
        return [s for s in self.sections[document or ""] if s.heading not in {f"Para {d}" for d in DEPARTMENTS if d != department}]

    def questions(self, stage: Stage, position: str, attempt: int) -> list[dict]:
        """Cada intento usa preguntas distintas a las del anterior. La primera opción del JSON es la correcta."""
        bank = self._questions[POSITIONS[position] if stage.document == "funcion" else stage.document]
        chosen = attempt % len(bank)
        out = []
        for i, (text, options, heading) in enumerate(bank[chosen]):
            shift = (i + chosen) % len(options)
            out.append({"question": text, "options": options[-shift:] + options[:-shift] if shift else options, "answer": shift, "heading": heading})
        return out

    def search(self, question: str, position: str, department: str, k: int = 3) -> tuple[list[Section], float]:
        """Mejores secciones y qué parte de la pregunta cubre la primera (0 a 1).

        ponytail: índice léxico en memoria; suficiente para unas 45 secciones. Con más material,
        pasar al Qdrant que ya usa el RAG comercial.
        """
        allowed = [s for name, items in self.sections.items() if not name.startswith("funcion-") or name == POSITIONS[position]
                   for s in items if s.heading not in {f"Para {d}" for d in DEPARTMENTS if d != department}]
        bags = [set(_stems(f"{s.title} {s.heading} {s.text}")) for s in allowed]
        words = set(_stems(question))
        if not words:
            return [], 0.0
        weight = {w: math.log(1 + len(bags) / (sum(w in bag for bag in bags) or 0.5)) for w in words}
        scored = sorted(((sum(weight[w] for w in words & bag), -i) for i, bag in enumerate(bags)), reverse=True)
        best = [allowed[-i] for score, i in scored[:k] if score > 0]
        return best, scored[0][0] / sum(weight.values())
