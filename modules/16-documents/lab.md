# Module 16 lab: CallHub as documents, on a real MongoDB

You need Docker (for MongoDB) and the lab's optional Python packages. The MongoDB image is about 800 MB; stage 4 removes it.

**Time: about 4 and a half hours in all.** Study guide 50 min, lab 2 h 35 min, challenge 40 min, review 25 min. Each stage below shows its own time.

**Warm-up first:** about 6 h 8 min. Rebuild modules 0 to 15 from memory before you start: follow [the warm-up](warmup.md).



## Before you start (2 min)

Start a branch for this module. New to Git? Do [Module 0](../00-git/README.md) first.

```bash
git switch main
git pull
git switch -c module-16-documents
```

## Stage 1. Run the baseline (20 min)

```bash
./lab venv
docker compose -f labs/16-documents/docker-compose.yml up -d
var/venv/bin/python labs/16-documents/explore.py
```

`./lab venv` installs `pymongo` (and `redis`, for module 17) into `var/venv`. From now on, `./lab check` uses it automatically.

The explorer stops at the first unfinished function. Read `labs/16-documents/data.py`: one tenant document and one call document. Which fields are nested? Which tenants have fields the others do not?

```bash
./lab check 16
```

- [ ] MongoDB is running, and I can describe one tenant document and one call document

## Stage 2. Decide the model before the code (20 min)

For each piece of data, write "embed" or "reference", and why:

- a tenant's feature list and business hours
- a call's events (created, ringing, answered, DTMF digits, completed)
- the tenant a call belongs to
- a call's recording file
- per-second jitter measurements for every call

Then answer: what happens to a call document if every DTMF digit is pushed into `events` for a three-hour call?

- [ ] My embed-or-reference list is written down, with one reason each

## Stage 3. Build it (1 h 15 min)

All in `labs/16-documents/docstore.py`. Run `./lab check 16` after each.

1. **`setup_validation`:** `db.drop_collection("calls")`, then `db.create_collection("calls", validator={"$jsonSchema": {...}})`. Required fields and the status enum are in the docstring.
2. **`create_indexes`:** `db.calls.create_index([("tenant", 1), ("created_at", -1)])`, and `db.sessions.create_index("expires_at", expireAfterSeconds=0)`.
3. **`recent_calls`:** `find({"tenant": ...}).sort("created_at", -1).limit(n)`.
4. **`tenants_with_feature`:** query the nested field with dot notation: `{"settings.features": feature}` matches if the array contains it.
5. **`minutes_by_queue`:** an aggregation: `$match` (tenant and date range), `$group` by `$queue` summing `$duration_seconds`, then divide by 60.
6. **`add_event`:** `update_one` with `{"$push": {"events": {"$each": [event], "$slice": -keep}}}`.

Stuck for more than 30 minutes? `./lab solution 16` shows the reference as a diff.

- [ ] `DocStoreTest` passes

## Stage 4. Measure and explain (30 min)

```bash
var/venv/bin/python labs/16-documents/explore.py
```

With the reference solution:

```text
MongoDB 7.0.50 at mongodb://127.0.0.1:27018
loaded 20,000 calls in 0.12 s
before indexes, newest calls for one tenant: plan ['SORT', 'COLLSCAN'], documents examined 20000
after indexes: plan ['LIMIT', 'FETCH', 'IXSCAN']
minutes by queue, tenant-007, January: {'billing': 835.55, 'general': 809.167, 'sales': 918.733, 'support': 664.15}
validator: rejected a call with status 'exploded'
```

Answer in `results/16-documents.md`:

1. What did the index change, in documents examined? Compare with module 4's Postgres plans.
2. Which of your stage 2 decisions would you change after building it?
3. What would CallHub keep in PostgreSQL, and what in a document store? Why not everything in one?

**What this does not prove:**

- Anything about sharding: one local MongoDB never chooses a shard key.
- Cost: on Cosmos DB, every query has a price in request units. Measure it there.

When you are done, stop MongoDB and free the disk:

```bash
docker compose -f labs/16-documents/docker-compose.yml down -v
docker rmi mongo:7.0
```

- [ ] Results file written, and the MongoDB container and image removed

### Optional: in the cloud (about 30 minutes)

Run the same checks against a managed database. Pick one:

**MongoDB Atlas on Azure** (your Atlas credits apply). In the Atlas web console: create a cluster, choose Azure as the cloud provider and a region near you, add your current IP address to the access list, create a database user, and copy the connection string ("Connect", then "Drivers").

**Azure Cosmos DB for MongoDB (vCore).** In the Azure portal: create a resource group, then an Azure Cosmos DB for MongoDB vCore cluster. Use a free tier if your region offers one, otherwise the smallest size, and allow your current IP address in its networking settings. Copy its connection string. (The Azure CLI has `az cosmosdb mongocluster create`, but it is a preview command and its example uses a much larger size.)

Then, with the connection string you copied:

```bash
read -s MONGODB_URI
export MONGODB_URI
./lab check 16
var/venv/bin/python labs/16-documents/explore.py
```

If a check fails on Cosmos DB, read the error: compatible is not identical, and finding the gap is the lesson. When you are done, delete the cluster (Atlas: Terminate; Azure: delete the resource group). A running cluster costs money every hour.

## Stage 5. Save it to Git (10 min)

```bash
./lab check 16
git status
git add -A
git status
git commit -m "Module 16: CallHub as documents on MongoDB"
git push -u origin module-16-documents
gh pr create --fill --base main
```

The second `git status` should list your work (labs/16-documents/docstore.py, results/16-documents.md) and nothing from `var/`. If something does not belong, take it out with `git restore --staged <file>` before you commit.

Open the pull request page (`gh pr view --web`) and read "Files changed" as a reviewer would. Merge it after the challenge, or now if you skip the challenge (the commands are at the end of the challenge).

- [ ] My work is committed, pushed, and has an open pull request

## Challenge: the bucket pattern (40 min)

Call quality is measured every second. A document per sample means millions of tiny documents, each with its own `_id` and index entries. Instead, group them: one document per call per minute.

Implement `record_sample` (one `update_one` with `upsert=True`, `$push` the sample, `$inc` the count and the jitter sum) and `average_jitter_by_minute`. The check sends 150 seconds of samples and expects exactly 3 documents.

Then work out the saving: for a 30-minute call sampled every second, how many documents and index entries does each design create?

When the challenge passes, save it to the same pull request, then merge:

```bash
./lab check 16
git add -A
git status
git commit -m "Module 16 challenge"
git push
gh pr merge --merge --delete-branch
git switch main
git pull
```

Next: [review](review.md).
