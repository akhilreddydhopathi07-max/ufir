"""Record what the Ask u-FIR parser returns for the control questions BEFORE the P22 question types exist (run once, at the
design commit). Writes only the question type per control question into data/ask/questions_p22.json. No answer is run."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src import service as S  # noqa: E402

S.configure(sys.argv[1])
from src.chat import assistant as A  # noqa: E402

p = ROOT / "data" / "ask" / "questions_p22.json"
d = json.loads(p.read_text(encoding="utf-8"))
cid = sys.argv[2]
d["controls"] = [{"q": q, "expect": A.parse(q.replace("{case_arrested}", cid)).intent} for q in d.pop("controls_questions", [c["q"] for c in d["controls"] if isinstance(c, dict)])]
p.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
print(len(d["controls"]), sum(1 for c in d["controls"] if c["expect"]))
