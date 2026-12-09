### Eval

**You own the experiment design. Plan, blind, run, synthesize.** Scale the design to the change: a mechanical fix gets no eval, and a control earns its place only when its result could change the decision to promote.

**Non-negotiables for blinding:**

- No `eval`, `test`, `judge`, `experiment`, `rubric`, `score`, `compare`, `benchmark`, `candidate`, or `arena` in any directory, file, or prompt the candidate sees.
- The candidate prompt looks like an organic user request. State the goal, not the meta. "build me a small todo cli" not "show me how you follow the skill chain".
- No chain-eliciting cues. Don't ask the candidate to list which skills or files they applied; that meta-prompt inflates citation behavior. Ask for design notes generally and grade chain-following from code shape, not self-report.
- Sanitize directory and slug names. Use project-shaped names a user might pick, not labels like `candidate-1` or `agent-a`.
- Don't tell the candidate other candidates exist.
- The judge can know it's judging but sees outputs by sanitized label only, never by model name.
- Comparing two variants: one judge scores both sets in a single pass on one scale, blind to which set each output came from. For a pairwise verdict, judge twice with the order swapped and count a verdict that flips as a tie. Check whether the winners are simply the longer outputs.

**Steps:**

1. **Frame and fix the bar first.** Before any run, write down the variants, the tasks, the checks, the rule for excluding a run, and the result that promotes the variant. Run the variant against an unchanged control on the same task and model. Add a task the edit should not affect when the edit could over-trigger or bloat unrelated work. For an edit with several parts, also run it with one part left out, so a clause that does nothing does not ride along. Write checks a script can decide first; write a rubric (3-6 concrete criteria) only for what a judge must score. Hold both back from candidates.
2. **Set up sanitized environments.** Per-candidate working dir with the variant in place. Plant any context an organic task would have: a project skeleton, the skills the candidate would naturally read.
3. **Author organic prompts.** What a user would type. No leakage of what's being measured. Run the control once first: a task the control always passes or always fails cannot show a difference, so replace it.
4. **Spawn N parallel candidates** on different models: pick the model per subagent when the tool allows it; otherwise run the harness's headless one-shot CLI on that model; if neither is possible, say model diversity was unavailable. Each works in its own sanitized dir, with the same prompt per task and model. When run-to-run variance could flip the verdict, run each task and model at least twice, report the spread, and call a gap inside it inconclusive.
5. **Grade with the scripted checks first.** When they decide the outcome, skip the judge. Otherwise spawn one blinded judge on a different model family, chosen the same way, with the labelled outputs and the rubric.
6. **Verify the chain from transcripts, not self-report.** Read each candidate's transcript via the **recall** skill (`python <recall skill dir>/scripts/sessions.py list`, then `transcript --session <id>`). Look at which files each candidate actually opened. Citing a skill is not reading it, and reading it is not applying it. Confirm the variant runs opened the variant and the control runs read no sibling variant, git history, or other run. Grade chain-following from the files it really read plus the shape of the code, never from the candidate's own claims. Report totals over every run you assigned before any total that drops runs.
7. **Read every candidate output yourself** end to end. Compare to the judge's verdict. Disagreement means a model is biased or the rubric is ambiguous. When the output is prose or a judgment call, show the operator blinded control-and-variant pairs. Synthesize.

**Reply:** variant under test, checks and rubric, per-candidate notes, the judge's verdict if one ran, the blinded pairs when shown, your synthesis, and a recommendation to promote, trim, or reject the variant.
