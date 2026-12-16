## Setting Up Scoped Agentic Users, Branch Privileges & Blast-Radius Controls

To give each agent its own identity and strictly limit what it can touch or push, combine 4 layers:

### Layer 1: Separate Bot Identities (Don't Share Your Personal Token)
Best option (GitHub Apps): Create one GitHub App per agent role (e.g., kinobody-research-agent[bot], kinobody-frontend-agent[bot], kinobody-backend-agent[bot]), installed only on KinoBody_LLM with minimal permissions (Contents: Read & Write, Pull requests: Read & Write — no Workflows, Administration, or Secrets).
Short-lived installation tokens (expire in 1 hour) minimize blast radius if a token leaks.
Simpler alternative: A dedicated bot GitHub account with a Fine-Grained PAT scoped solely to KinoBody_LLM.
In each agent's local clone/worktree, set its author explicitly so commit history is auditable:
bash
git config user.name "kinobody-research-agent[bot]"
git config user.email "kinobody-research-agent[bot]@users.noreply.github.com"
Layer 2: Branch Naming + GitHub Repository Rulesets

Enforce branch-level privileges in GitHub → Settings → Rules → Rulesets:

main (Protected):
Block direct pushes, force-pushes, and branch deletion for everyone (including all bots).
Require a Pull Request + human approval (@Oushesh) + passing CI checks before merge.
Role-scoped branch prefixes (e.g. agent/research/*, agent/frontend/*, agent/backend/*):
Only allow an agent to push to its own prefix (e.g., via a ruleset restricting branch creation/updates or a pre-merge check).
Agents can open PRs from agent/<role>/<feature> → main, but can never merge their own PRs.
Layer 3: Path-Scoped Blast Radius (CODEOWNERS + GitHub Actions Gate)

Because GitHub tokens are repo-wide rather than folder-scoped, enforce directory blast radius with a lightweight CI check + .github/CODEOWNERS:

.github/CODEOWNERS:
text
*                  @Oushesh
/backend/          @Oushesh
/transcriber/      @Oushesh
/.github/          @Oushesh
Path-Guard GitHub Action (required status check on PRs):
If PR branch starts with agent/research/, fail CI if any changed file is outside docs/ or research/.
If PR branch starts with agent/frontend/, fail CI if any changed file touches backend/, transcriber/, or .github/.
This guarantees a research agent can never sneak changes into backend auth, Rust code, or CI workflows.
Layer 4: Local Isolation (git worktree)

Give each agent its own isolated directory & branch so parallel agents never overwrite each other's files:

bash
git worktree add ../KinoBody_research -b agent/research/sauna-trials
git worktree add ../KinoBody_frontend -b agent/frontend/scorecard-charts

(You can also use /teamwork when you want multiple autonomous agents collaborating across isolated workspaces on a larger feature.)

If you'd like, I can generate .github/CODEOWNERS and a .github/workflows/agent-blast-radius.yml path-guard workflow directly in this repo so branch blast-radius rules are enforced automatically.


## Settings and Payments
   Need to move the Github private to Githup paid for the Ai users and AI agents code spaces.
   4usd per month. 

   