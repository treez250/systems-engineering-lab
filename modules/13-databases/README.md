# Module 13. Choosing a database: the right store for each question

Inspired by Martin Kleppmann's book "Designing Data-Intensive Applications" and the public writing of the database teams in modules 4 and 8.
Time: about 5 hours in all (study guide 1 h, lab 3 h, challenge 30 min, review 25 min). You build: the same CallHub data answered five ways (relational, search index, graph query, time-series rollup, key-value cache, vector search), measured side by side. Challenge: hybrid search.

The [field guide](field-guide.md) is the reference for this module: every kind of database, when to use it, when not to, and what it is called on Azure, AWS and MongoDB Atlas.

![Which store answers which question](diagram.svg)

## The problem, as a story

CallHub keeps everything in one relational table. It works, until the product asks new questions:

- "Find calls where the customer asked for a refund and wanted to cancel." (search)
- "Which numbers are within 4 calls of this fraud number?" (graph)
- "Minutes per queue per day, for the last 30 days." (analytics)
- "Is this session still valid?" asked thousands of times a second. (key-value)
- "Find calls like this one, even if they use different words." (vector)

Each question can be answered with SQL. But each is a different shape of work, and each shape has a kind of database built for it. The skill is knowing which shape you have, and when one general database is still the right answer.

## The one question to ask first

**What will you ask the data, how often, and how fast must it answer?** Not "which database is popular".

| Your access pattern | Shape | Built for it |
|---|---|---|
| Read and change individual records, with rules that must always hold (money, bookings, users) | OLTP | Relational: PostgreSQL, Azure SQL |
| Get or set a value by key, very fast, often with expiry | Key-value | Redis, Azure Managed Redis |
| Records with varied, nested shapes, read whole by id | Document | MongoDB, Cosmos DB |
| Huge write volume, always queried by one key (a user's messages, a device's readings) | Wide-column | Cassandra, ScyllaDB |
| Find text by words, with ranking | Search | Elasticsearch, Azure AI Search |
| Measurements over time: append, roll up, expire | Time-series | Azure Data Explorer, TimescaleDB |
| Scan and aggregate millions of rows, a few columns at a time | Columnar analytics | ClickHouse, DuckDB, Microsoft Fabric |
| Follow relationships many hops deep | Graph | Neo4j, Cosmos DB for Gremlin |
| Find the nearest meaning | Vector | pgvector, Azure AI Search, Cosmos DB |
| Big files (recordings, exports) | Object storage | Azure Blob Storage, S3 |

## Why the shapes need different machinery

- **Search:** a relational table scans every row for `LIKE '%refund%'`. A search engine keeps an **inverted index**: for each word, the list of documents containing it. Finding "refund AND cancel" is intersecting two lists.
- **Graph:** "friends of friends of friends" in SQL is repeated joins, or worse, one query per node from application code. A graph query walks the relationships in one request. The win is mostly fewer round trips.
- **Analytics:** a row store reads whole rows to sum one column. A **column store** keeps each column together, compresses it well (a column of four queue names is nearly free), and reads only the columns the query needs. Time-series databases add **rollups**: pre-computed totals per minute, hour or day.
- **Key-value:** a hash table in memory. No query planner, no disk, often no network round trip if it is local. **TTL** (time to live) and **LRU eviction** (drop the least recently used when full) are the two features that make it a cache.
- **Vector:** text (or audio, or images) becomes a list of numbers from an embedding model; similar meaning gives nearby vectors. The database finds the nearest ones. Keyword search finds words; vector search finds meaning. Real systems combine both ("hybrid search").

## The case for one database

Every extra database is something to run, back up, secure, monitor, pay for and keep in sync. Module 10's lesson applies: prefer boring.

PostgreSQL alone covers a surprising amount: full-text search, JSON documents, recursive graph queries, and vectors with the pgvector extension. Start there. Add a specialised store when you can name the question it answers and the measurement that says Postgres is no longer enough.

When you do add one, decide which store is the **source of truth** and which are **derived** (rebuilt from the truth, like a search index or a cache). Derived stores can be thrown away and rebuilt; the source of truth cannot.

## When to use it, and what it costs

- Specialised stores pay off at scale, or when the shape is far from relational (meaning-based search, deep graphs, billions of time-series points).
- Costs: another system to operate, data to keep in sync, a new failure mode (the copies disagree), another bill.
- Failure modes: picking by popularity; adding a cache before measuring; two sources of truth; a search index nobody can rebuild.

## On a voice platform

Calls and billing: relational. Live call state and rate limits: key-value. Transcripts: search, and vectors for "find similar calls". Per-second audio quality metrics: time-series. Reports across months of calls: columnar. Fraud rings: graph. Recordings: object storage. BabelStream touches nearly every row of that table.

## Read

- The [field guide](field-guide.md) for this module
- Designing Data-Intensive Applications, Martin Kleppmann, chapters 2 and 3 (data models, and storage and retrieval)
- [How Discord stores trillions of messages](https://discord.com/blog/how-discord-stores-trillions-of-messages) (module 8): a wide-column store chosen for one access pattern
- [How Figma's databases team lived to tell the scale](https://www.figma.com/blog/how-figmas-databases-team-lived-to-tell-the-scale/) (module 4): staying on Postgres as long as possible

## Files you will touch

- `labs/13-databases/stores.py`: everything in the lab and the challenge
- `labs/13-databases/baseline.py` holds the simple relational answers you compare against

Next: [the lab](lab.md).
