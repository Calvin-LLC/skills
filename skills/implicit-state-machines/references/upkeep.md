# Upkeep: a check the next agent can run, and bringing stale models back

A model proves a property of what it describes. When the code changes and the model does not, the check keeps passing on code that no longer exists, and that pass looks like a proof.

## The project's verify skill

Written once, after the full rerun passes, as a skill in the project's own skills folder with frontmatter that names the area and says when to use it. An agent who reads it cold, mid-change, must be able to do four things from it alone:

1. Tell whether a change touches modeled code: the files and functions each machine covers, copied from the ledger.
2. Run every config with one command and read the result: which configs pass, which pins must still fail and with which exit code.
3. Tell a real bug from a model error: replay the counterexample against the code, step by step.
4. Update the model when the change is intended, then move that machine's confirmed-at commit in the ledger. The commit moves only after the model is confirmed to describe the code at it.

Use the repo's real commands, paths, and nouns. Leave no placeholder. State each promise and its harm in one plain sentence, so the operator can act on a result without reading TLA+.

Prove the skill before handing off. Follow it as the next agent would, on a scratch change that breaks one promise in the real code. It must catch the break. Drop the scratch change and confirm every config is back where it started. A verify skill that was never run is a draft.

## The upkeep pass

For changes that skipped the verify skill: merges, edits made without it, drift over many commits. Edit only specs, configs, the ledger, and the verify skill. Product code changes only when the operator asks. Never weaken an invariant or narrow a model to reach a pass.

1. Find the machines from `formal/README.md`. For each, collect the promise, the covered code, the bounds, the run command, and the confirmed-at commit. With no such commit, use the last commit that changed the spec and say so.
2. Run every config as it is and record the result. A pass here says the old description still holds, not that the code is right.
3. Read every change to covered code since the confirmed-at commit: the diff and each commit message. Follow code that moved: a renamed or split function is still covered. Look for new code that writes the state a machine owns. Sort each change:
   - no effect on what the model describes, judged against the spec, not the commit message
   - the model no longer describes the code: one indivisible step became two, a branch or a writer appeared, a guard moved
   - the promise changed on purpose, with evidence in the change: a doc comment, a test, the changelog
   - the promise may be broken: the code changed and nothing says the promise did
4. Update from the code, not from the result. Rewrite each changed action so it again cites code a reviewer can open, before rerunning. Change an invariant only for a promise that changed on purpose, and record the old wording, the new wording, and the evidence. Keep the bounds unless the change makes them wrong.
5. Rerun and judge each result.
   - Pass: the updated model may have lost the ability to fail. Break the new code the way the invariant guards against, confirm the check catches it, then drop the break.
   - Fail: replay the trace against the code. A step the code cannot take is a model error: fix the model and say what was wrong. A trace the code can take is a defect: name the commit that introduced it and rank it as in the verdict ledger.
6. Update the ledger and the verify skill: covered code, commands, bounds, and the confirmed-at commit, which stays put for a machine you could not bring back in line. Then follow the verify skill once.

Give each machine one outcome: in sync, updated, bug, or blocked with the exact reason. A machine can be both updated and bug. Say outright which failures were drift in the model and which are defects in the code, and when a check that passed before the update fails after it, say the old pass was on a stale description. Put the model updates in a change of their own, apart from any product fix.
