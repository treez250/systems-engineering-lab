# Module 16. Document databases: MongoDB, Cosmos DB and how to model documents

Inspired by MongoDB's public schema design patterns and the Azure Cosmos DB documentation.
Time: about 4 and a half hours in all (study guide 50 min, lab 2 h 35 min, challenge 40 min, review 25 min). You build: CallHub's tenants and calls as documents in a real MongoDB, with validation, a compound index, a TTL index, an aggregation and bounded arrays. Challenge: the bucket pattern for per-second call quality.

![Embed or reference, and what an index changes](diagram.svg)

## The problem, as a story

Every tenant's settings look different. One has single sign-on, one has business hours in London, one has five features switched on and custom IVR menus. In a relational database that is a dozen tables, or one `settings` column full of JSON nobody can query.

A document database stores each tenant as one JSON-like document, nested however it needs to be, and still lets you query and index any field inside it. Read the tenant: one lookup, everything there.

The catch is that the freedom moves the design work from the schema to your access patterns. Model it badly and you get documents that grow forever, or a hundred queries to build one page.

## Vocabulary

| Term | Plain meaning |
|---|---|
| Document | A JSON-like record (BSON in MongoDB), with nested objects and arrays |
| Collection | A group of documents, roughly a table, without a fixed schema |
| Embed | Put related data inside the document (a call's events inside the call) |
| Reference | Store an id and look the other document up (a call's tenant id) |
| Schema validation | Rules the database enforces on documents (`$jsonSchema`) |
| Compound index | An index on several fields, in order: `(tenant, created_at)` |
| TTL index | An index that makes the database delete documents when a date field passes |
| Aggregation pipeline | Stages such as `$match`, `$group`, `$sort` that transform documents, like SQL's GROUP BY |
| Bucket pattern | Group many small measurements into one document per time window |
| Request unit (RU) | Cosmos DB's unit of cost for reads, writes and queries |
| Partition key / shard key | The field that decides which server holds a document |

## Embed or reference

Embed when the data is read together, belongs to one parent, and has a limit:

- a call's events (but keep only the newest 50)
- a tenant's settings
- an order's line items

Reference when the data is shared, large, unbounded, or changes on its own:

- the tenant a call belongs to
- a user's call history (could be millions)
- recordings (store them in Blob Storage, keep the path)

A MongoDB document can be at most 16 MB. An array that grows with every event will hit it eventually, and long before that every read and write moves the whole growing document.

## Indexes matter as much as in SQL

Without an index, "newest 20 calls for tenant 7" scans every document (a `COLLSCAN`) and sorts them in memory. In the lab, a compound index on `(tenant, created_at)` turned a 20,000-document scan into an index walk that stops after 20. `explain()` shows which one you got, exactly like PostgreSQL's `EXPLAIN` in module 4.

## MongoDB and Azure

| Option | What it is | Good for |
|---|---|---|
| MongoDB Atlas on Azure | MongoDB's own managed service, running in Azure regions | Full MongoDB features; your Atlas credits apply |
| Azure Cosmos DB for MongoDB (vCore) | A MongoDB-compatible cluster service from Microsoft | Teams that want Azure billing, networking and identity, with MongoDB drivers |
| Azure Cosmos DB for MongoDB (RU) | MongoDB API on Cosmos DB's request-unit engine | Global distribution, serverless use |
| Azure Cosmos DB for NoSQL | Cosmos DB's own document API and SDKs | New Azure-native apps; the richest Cosmos DB features |

"Compatible" is not "identical": check the feature support pages for the commands you rely on. In this lab, run the same checks against your cloud database and read any differences.

Running MongoDB yourself in Docker on a Mac: MongoDB 8 refuses to start on Docker Desktop's current Linux kernel (a known incompatibility, MongoDB issue SERVER-121912), so this lab uses MongoDB 7.0 locally. Atlas and Cosmos DB are not affected.

## When to use it, and what it costs

- Use documents when records are naturally nested, vary in shape, and are read whole by id: settings, catalogues, profiles, event envelopes.
- Costs: joins (`$lookup`) are possible but not the strength; multi-document transactions exist but are slower; you must design for your access patterns up front.
- Failure modes: unbounded arrays; one collection per tenant (thousands of collections); no validation, so bad data piles up; a shard key that sends all writes to one server.

## On a voice platform

Tenant routing rules, IVR menus and per-tenant feature settings are documents. A call with its last 50 events embedded reads in one lookup. Per-second media quality samples are a classic bucket-pattern workload. Billing stays relational.

## Read

- [Data modeling](https://www.mongodb.com/docs/manual/data-modeling/), MongoDB manual
- [Building with patterns](https://www.mongodb.com/blog/post/building-with-patterns-a-summary), MongoDB blog (the bucket pattern and others)
- [Azure Cosmos DB for MongoDB](https://learn.microsoft.com/azure/cosmos-db/mongodb/introduction), Microsoft Learn
- The [field guide](../13-databases/field-guide.md) from module 13

## Files you will touch

- `labs/16-documents/docstore.py`: everything in the lab and the challenge

Next: [the lab](lab.md).
