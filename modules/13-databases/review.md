# Module 13 review (25 min)

## Cheat sheet

- Start from the question: what will you ask, how often, how fast.
- Relational for correctness; key-value for speed by key; document for whole records by id; wide-column for huge writes by one key.
- Search engines keep inverted indexes; columnar stores read only the needed columns; time-series stores roll up and expire.
- Graph stores walk relationships in one request; a recursive CTE often does too.
- Vector search finds meaning; keyword search finds words; hybrid search fuses both.
- Every extra store costs operations, sync and money. PostgreSQL covers more than people expect.
- Decide the source of truth. Everything else is derived and rebuildable.
- On Azure: PostgreSQL or Azure SQL, Cosmos DB, Azure Managed Redis (not the retiring Azure Cache for Redis), Azure AI Search, Azure Data Explorer, Fabric, Blob Storage.

## Flashcards

<details><summary>What is an inverted index?</summary>

For each word, the list of documents that contain it. Searching becomes intersecting lists instead of scanning text.

</details>

<details><summary>Why are analytics databases columnar?</summary>

Reports read a few columns from many rows. Storing each column together means reading only those columns, and similar values compress very well.

</details>

<details><summary>What do TTL and LRU mean in a cache?</summary>

TTL: each entry expires after a set time. LRU: when full, drop the least recently used entry first.

</details>

<details><summary>What does a graph database save you, compared with querying from application code?</summary>

Round trips. Walking hops one query at a time costs a network round trip per query; a graph query (or recursive CTE) is one request.

</details>

<details><summary>Why combine keyword and vector search?</summary>

Keyword search is exact about names, codes and rare words; vector search finds meaning. Each misses what the other finds.

</details>

<details><summary>What is a derived store?</summary>

One that can be rebuilt from the source of truth, such as a search index, cache or rollup. Losing it is an inconvenience, not data loss.

</details>

<details><summary>Which Redis service should you use for new work on Azure?</summary>

Azure Managed Redis. Azure Cache for Redis is being retired.

</details>

## Interview questions

**1. How do you choose a database for a new feature?**
Start from the access patterns: the queries, their frequency, latency targets, consistency needs and data volume. Default to the relational database you already run. Add a specialised store only for a question it answers clearly better, decide which store is the source of truth, and plan how derived stores stay in sync and get rebuilt.

**2. SQL or NoSQL?**
The wrong question. Ask about access patterns and guarantees. Relational fits most products and keeps options open. Document, key-value and wide-column stores trade query flexibility for scale or speed along one access path.

**3. How would you add semantic search to an existing app?**
Generate embeddings for the text, store them next to the rows (pgvector) or in a search service, index them for approximate nearest neighbour search, and combine with keyword search using rank fusion. Re-embed when the model changes.

**4. When would you not add a cache?**
When the database is fast enough, when the data changes faster than it is read, or when stale reads would be wrong. A cache is another store to invalidate and operate (module 17).

## Explain it without notes

For each of these, name the kind of store and one reason: call records, live call state, transcripts people search, call quality per second, monthly reports, fraud rings, recordings.

## Write a decision record

`docs/architecture/adr-1301-callhub-data-stores.md`: for CallHub on Azure, the source of truth, each derived store you would add (and its Azure service), how it stays in sync, and what you would keep inside PostgreSQL instead.

## Portfolio write-up

```markdown
## One dataset, five kinds of database

**Problem.** One relational table answered every question, slowly or badly for some.
**Approach.** (FTS5 inverted index, recursive graph query, time-series rollup, TTL+LRU cache, vector search, hybrid fusion)
**Evidence.** (the workload table; keyword search found 40% of refund requests, vector search found the rest)
**Tradeoffs.** (each derived store needs sync and rebuilding; more to operate)
**Next improvement.** (for example: the same lab on Azure Database for PostgreSQL with pgvector)
```
