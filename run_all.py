"""
run_all.py — regenerate everything from data/raw/.

    python run_all.py            # load -> checks -> clean -> checks -> explore
    python run_all.py --no-explore

Stops if an invariant fails after cleaning. Logs go to output/run.log.
"""
import io
import sys
import contextlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
import config as C  # noqa: E402
import load, checks, clean  # noqa: E402
import explore_01_income, explore_02_geography, explore_03_agi_channel  # noqa: E402
import explore_04_cleaning_sensitivity  # noqa: E402
import explore_05_agi_correlates  # noqa: E402


class Tee(io.TextIOBase):
    def __init__(self, *streams): self.streams = streams
    def write(self, s):
        for st in self.streams: st.write(s)
        return len(s)
    def flush(self):
        for st in self.streams: st.flush()

# Hi 
def main(explore=True):
    (C.ROOT / "output").mkdir(exist_ok=True)
    with open(C.ROOT / "output" / "run.log", "w", encoding="utf-8", newline="\n") as logf, contextlib.redirect_stdout(Tee(sys.stdout, logf)):
        print("## 1. load"); raw, students, matches = load.main()
        print("\n## 2. checks on interim"); checks.run(raw, students, matches, tag="interim_")
        print("\n## 3. clean"); s, m = clean.main()
        print("\n## 4. checks on processed"); fails = checks.run(raw, s, m, tag="processed_")
        if fails:
            print("\nSTOP: invariants failed after cleaning:", *fails, sep="\n  ")
            return 1
        if explore:
            print("\n## 5. explore_01_income"); explore_01_income.main()
            print("\n## 6. explore_02_geography"); explore_02_geography.main()
            print("\n## 7. explore_03_agi_channel"); explore_03_agi_channel.main()
            print("\n## 8. explore_04_cleaning_sensitivity"); explore_04_cleaning_sensitivity.main()
            print("\n## 9. explore_05_agi_correlates"); explore_05_agi_correlates.main()
        print("\ndone. figures -> output/figures, tables -> output/tables, log -> output/run.log, rules -> CLEANING.md")
    return 0


if __name__ == "__main__":
    sys.exit(main(explore="--no-explore" not in sys.argv))
