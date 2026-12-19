# Module 16 review (25 min)

## Cheat sheet

- Documents fit nested, varied records read whole by id.
- Embed what is read together, owned by one parent and bounded. Reference what is shared, large or unbounded.
- Bound every array (`$push` with `$slice`). Documents are capped at 16 MB.
- Validate with `$jsonSchema`; flexible is not the same as unchecked.
- Index for your queries: compound indexes in the order of equality, then sort. Check `explain()`.
- TTL indexes expire documents for you: sessions, temporary tokens.
- Aggregation pipelines do grouping and reshaping inside the database.
- Bucket pattern for time-series: one document per entity per window.
- On Azure: MongoDB Atlas on Azure, or Cosmos DB for MongoDB (vCore or RU), or Cosmos DB for NoSQL.

## Flashcards

<details><summary>When do you embed instead of reference?</summary>

When the data is read with its parent, belongs only to it, and stays small and bounded.

</details>

<details><summary>Why is an unbounded array a problem?</summary>

The document keeps growing: every read and update moves more bytes, and it will eventually hit the 16 MB limit.

</details>

<details><summary>What does a TTL index do?</summary>

The database deletes each document once its indexed date field passes (plus expireAfterSeconds).

</details>

<details><summary>What does COLLSCAN in explain() tell you?</summary>

The query read every document in the collection: you are missing an index for it.

</details>

<details><summary>What is the bucket pattern?</summary>

Grouping many small time-series measurements into one document per window, with running totals, instead of one document each.

</details>

<details><summary>What is a request unit?</summary>

Cosmos DB's normalised cost of an operation. You provision or pay for RU/s; heavier queries cost more RUs.

</details>

## Interview questions

**1. When would you choose MongoDB over PostgreSQL?**
When the data is naturally document-shaped, varies by record, is read whole by key, and the team wants to evolve it without migrations, or needs built-in sharding for that shape. PostgreSQL with `jsonb` covers many of the same cases while keeping joins and transactions, so it is often the default.

**2. How do you design a document schema?**
From the access patterns: list the queries, then embed what is read together and bounded, reference what is shared or unbounded, add validation, and index each frequent query. Revisit with `explain()` and real data.

**3. What is a shard key and why does it matter?**
The field that decides which shard stores a document. A good key spreads writes evenly and lets common queries go to one shard; a bad one creates a hot shard or forces every query to ask every shard.

## Explain it without notes

Sketch a call document with embedded events, and say what changes when the call runs for three hours.

## Write a decision record

`docs/architecture/adr-1601-tenant-settings.md`: where tenant settings live (a document store, or PostgreSQL `jsonb`), which Azure service, and how they are validated.

## Portfolio write-up

```markdown
## CallHub as documents on MongoDB

**Problem.** Tenant settings vary by tenant; call events grow; quality samples arrive every second.
**Approach.** (embed vs reference; $jsonSchema validation; compound and TTL indexes; aggregation; bounded arrays; buckets)
**Evidence.** (explain() before and after: COLLSCAN of 20,000 to an IXSCAN; the checks on local MongoDB and on Atlas or Cosmos DB)
**Tradeoffs.** (no joins by default; design up front)
**Next improvement.** (for example: choose a shard key for calls, and measure RU cost on Cosmos DB)
```
