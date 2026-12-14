# Working on this repo

- After pushing to the working branch, also push the same commits to `main`
  (`git push origin HEAD:main`). The owner asked for `main` to stay up to date.
- Log every simulation run in `results/boat.md` (or a results file for the task),
  with each type's picks, what came from the mind vs. the motor, and what to fix.
- Default simulation types: INTP, ESFJ, ENFP, INTJ.
- Tests: `python -m pytest -q`. Offline smoke run:
  `python -m mbti_llm.run --task prompts/boat.yaml --types INTP --llm echo`.
