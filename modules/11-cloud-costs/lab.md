# Module 11 lab: model three ways to host CallHub, then find what flips the answer

**Time: about 4 hours in all.** Study guide 35 min, lab 2 h 40 min, challenge 30 min, review 20 min. Each stage below shows its own time.

**Warm-up first:** about 4 h 3 min. Rebuild modules 0 to 10 from memory before you start: follow [the warm-up](warmup.md).



## Before you start (2 min)

Start a branch for this module. New to Git? Do [Module 0](../00-git/README.md) first.

```bash
git switch main
git pull
git switch -c module-11-cloud-costs
```

## Stage 1. Read the assumptions (15 min)

```bash
cat labs/11-cost/assumptions.example.json
```

These are round, illustrative numbers chosen so you can check the arithmetic by hand. They are not market prices. The model must never be trusted further than its inputs.

For each number, write in your notes: where would a real value come from? (A quote, an invoice, a measurement, a salary band.)

- [ ] I know the source I would use for every input

## Stage 2. Implement the model (1 h)

Open `labs/11-cost/model.py`. Each function's docstring gives its formula exactly. Implement them in order:

1. `servers_needed`: per site, ceil(peak x (1 + headroom) / 100 x servers per 100 rps); times sites; plus ceil(total x spares ratio).
2. `cloud_monthly`: compute on the *average* load, a managed database, storage, egress, people. Two or more sites add a premium to compute and database.
3. `dedicated_monthly`: rented servers for the peak, bandwidth above the included quota, storage, people, migration spread over its months.
4. `owned_monthly`: servers including spares, priced over their life; colocation; transit; storage; people; migration.
5. `recommend`: the cheapest option and all three totals.

Watch for one trap: `ceil(100 x 1.0 / 100 x 1)` must be 1, but floating point can make it 1.0000000000000002. Round before you take the ceiling.

```bash
./lab check 11
python3 labs/11-cost/model.py
```

The checks compare your numbers with hand-worked totals:

```text
cloud           15,250 / month   (compute 3,000, database 3,750, storage 100, egress 900, labor 7,500)
dedicated       20,740 / month   (servers 8, rent 3,200, bandwidth 0, storage 40, labor 15,000, migration 2,500)
owned           28,040 / month   (servers 10, hardware 1,500, colo 1,500, bandwidth 20, storage 20, labor 22,500, migration 2,500)
cheapest: cloud
```

- [ ] `ModelTest` passes, and I checked one total by hand

## Stage 3. Find what moves the answer (30 min)

Sweep one assumption at a time:

```bash
python3 labs/11-cost/model.py --sweep workload.peak_rps=300,1000,3000,10000,30000
python3 labs/11-cost/model.py --sweep staffing.owned_ops_fte=0.5,1,1.5,3
python3 labs/11-cost/model.py --sweep availability.sites=1,2
python3 labs/11-cost/model.py --sweep workload.avg_rps=60,150,300
```

From the reference model:

```text
           workload.peak_rps       cloud   dedicated       owned   cheapest
                         300      15,250      20,740      28,040   cloud
                        1000      22,250      27,940      34,640   cloud
                        3000      42,250      48,740      53,240   cloud
                       10000     112,250     121,540     118,640   cloud
                       30000     312,250     329,540     305,840   owned
      staffing.owned_ops_fte       cloud   dedicated       owned   cheapest
                         0.5      15,250      20,740      13,040   owned
                           1      15,250      20,740      20,540   cloud
```

Two things flipped the answer: scale, and how many people owning really needs. Sweeping `avg_rps` toward `peak_rps` shows the third: flat load removes the cloud's autoscaling advantage.

- [ ] I found at least two assumptions that flip the recommendation

## Stage 4. Write the decision memo (45 min)

Create `results/11-cloud-costs-memo.md`. One page:

1. **Recommendation**, in one sentence, with the condition it depends on. Example shape: "Stay on cloud while peak traffic is under X and we do not have Y people who already run hardware."
2. **Assumptions**, each with its source.
3. **What flips it**, with the sweep tables.
4. **What is not in the model:** latency, data residency, vendor lock-in, the cost of being wrong, the team's time to learn.
5. **When to revisit:** concrete triggers, such as a traffic level or a price change.

**What this does not prove:**

- Anything about real prices. Replace every number before using the memo for a decision.
- That people costs scale linearly. In reality they jump: you cannot hire half a person.
- That hardware lasts 60 months, or that the migration costs what you guessed.

- [ ] The memo states a recommendation and the exact conditions that would change it

## Stage 5. Save it to Git (10 min)

```bash
./lab check 11
git status
git add -A
git status
git commit -m "Module 11: hosting cost model and memo"
git push -u origin module-11-cloud-costs
gh pr create --fill --base main
```

The second `git status` should list your work (labs/11-cost/model.py, results/11-cloud-costs-memo.md) and nothing from `var/`. If something does not belong, take it out with `git restore --staged <file>` before you commit.

Open the pull request page (`gh pr view --web`) and read "Files changed" as a reviewer would. Merge it after the challenge, or now if you skip the challenge (the commands are at the end of the challenge).

- [ ] My work is committed, pushed, and has an open pull request

## Challenge: the break-even point (30 min)

Implement `breakeven(a, path, low, high, cheaper_then, cheaper_before)` with bisection, to within 1% of the range. Return `None` if the order does not flip inside the range.

```python
import sys; sys.path.insert(0, "labs/11-cost"); import model
a = model.load("labs/11-cost/assumptions.example.json")
print(model.breakeven(a, "workload.peak_rps", 300, 30000, "owned", "cloud"))
print(model.breakeven(a, "workload.peak_rps", 300, 30000, "dedicated", "cloud"))
```

With the example numbers, owning starts to pay at roughly 20,000 requests a second at peak, and dedicated never beats cloud in that range. Explain why the crossover is a band rather than a point. (Hint: you cannot buy 0.3 of a server.)

When the challenge passes, save it to the same pull request, then merge:

```bash
./lab check 11
git add -A
git status
git commit -m "Module 11 challenge"
git push
gh pr merge --merge --delete-branch
git switch main
git pull
```

Next: [review](review.md).
