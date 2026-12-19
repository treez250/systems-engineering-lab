# Database field guide

Every major kind of database: what it is, when to use it, when not to, and what it is called on Azure, AWS and MongoDB Atlas. Azure is listed first.

Service names and free offers change. Check the provider's current documentation and pricing page before you build. The note on Redis below is a good example of why.

## The decision, in five questions

1. **Does it hold money, bookings, accounts or anything that must never be half-written?** Start relational. Transactions and constraints are the point.
2. **Will one key or one id answer most reads?** Key-value (fast, often in memory) or document (the whole record in one read).
3. **Is it text people search, or meaning they look for?** Search index, vector index, or both together.
4. **Is it measurements over time, or reports over millions of rows?** Time-series or columnar analytics, usually fed from the main database.
5. **Is it relationships many hops deep?** Graph, but try a recursive SQL query first.

If none of these is clearly true, use PostgreSQL (or Azure SQL) and revisit when a measurement says otherwise.

## Relational (OLTP)

| | |
|---|---|
| What | Tables of rows, joined by keys, changed in ACID transactions, queried with SQL |
| Stores data as | Rows in B-tree pages, plus a write-ahead log (module 14) |
| Use when | Correctness matters: billing, users, orders, call records. Questions you have not thought of yet |
| Avoid when | Write volume beyond one large machine, with no natural way to shard; meaning-based search at scale |
| Open source | PostgreSQL, MySQL, MariaDB, SQLite (embedded) |
| Azure | Azure Database for PostgreSQL (Flexible Server), Azure SQL Database, Azure SQL Managed Instance, Azure Database for MySQL |
| AWS | Amazon RDS, Amazon Aurora |
| CallHub | `call_sessions`, `usage_records`, tenants (the whole starter app) |

## Distributed SQL

| | |
|---|---|
| What | SQL and transactions, spread across many machines and regions automatically |
| Use when | You need relational guarantees and more write capacity or regions than one machine gives |
| Avoid when | One machine is enough: you pay in latency (consensus between nodes) and cost |
| Open source | CockroachDB, YugabyteDB, Citus (sharded PostgreSQL) |
| Azure | Sharded PostgreSQL based on Citus; Azure Cosmos DB with multi-region writes (not SQL-relational) |
| Others | Google Spanner |
| CallHub | Only if one tenant's call log outgrows a large Postgres (module 4 shows the steps before that) |

## Key-value and cache

| | |
|---|---|
| What | `get(key)` and `set(key, value)`, usually in memory, with expiry (TTL) and eviction |
| Use when | Sessions, rate limits, idempotency keys, caching expensive reads, leaderboards, simple queues |
| Avoid when | It would be the only copy of data you cannot lose (most caches can evict or lose data on restart) |
| Open source | Redis, Valkey, Memcached; RocksDB (embedded, on disk) |
| Azure | **Azure Managed Redis.** Microsoft is retiring Azure Cache for Redis: new caches are blocked from 2026, and existing ones retire by 2028 (2027 for the Enterprise tiers). Build new work on Azure Managed Redis. Azure Table Storage is a cheap, simple key-value store on disk |
| AWS | Amazon ElastiCache, Amazon MemoryDB, Amazon DynamoDB (durable key-value) |
| CallHub | Live call state, rate limits per tenant, the idempotency keys of module 1 at very high volume |

## Document

| | |
|---|---|
| What | JSON-like documents, each read and written whole, with indexes on fields |
| Stores data as | One document per record, usually nested; grouped in collections |
| Use when | Records with varied or nested shapes that you read by id: a tenant's settings, a product catalogue, a call with its events embedded |
| Avoid when | You need many joins across collections, or transactions across many documents as the normal case |
| Open source | MongoDB, Couchbase, FerretDB; PostgreSQL `jsonb` |
| Azure | Azure Cosmos DB for NoSQL; Azure Cosmos DB for MongoDB (vCore and RU models); MongoDB Atlas on Azure |
| AWS | Amazon DocumentDB, Amazon DynamoDB; MongoDB Atlas on AWS |
| CallHub | Per-tenant routing and feature settings; module 16 builds this |

## Wide-column

| | |
|---|---|
| What | Rows grouped by a partition key, sorted within the partition, spread over many machines |
| Stores data as | LSM trees (module 14): very fast writes |
| Use when | Enormous write volume always queried by one key: messages per channel, readings per device, events per call |
| Avoid when | You need ad hoc queries, joins, or you do not know your access patterns yet. Design the table around the query |
| Open source | Apache Cassandra, ScyllaDB, HBase |
| Azure | Azure Managed Instance for Apache Cassandra; Azure Cosmos DB for Apache Cassandra |
| AWS | Amazon Keyspaces |
| CallHub | Per-call media quality events at millions of calls a day. Discord's message store (module 8) |

## Search engine

| | |
|---|---|
| What | An inverted index from words to documents, with relevance ranking, stemming, typo tolerance, facets |
| Use when | People type words and expect ranked results: transcripts, knowledge bases, logs |
| Avoid when | As the source of truth. Feed it from the database, and be able to rebuild it |
| Open source | Elasticsearch, OpenSearch, Apache Solr, Meilisearch, Typesense; PostgreSQL full-text search; SQLite FTS5 (this lab) |
| Azure | Azure AI Search (keyword, vector and hybrid search) |
| AWS | Amazon OpenSearch Service |
| CallHub | "Find calls where the customer mentioned cancelling" |

## Time-series and logs

| | |
|---|---|
| What | Append-only measurements with a timestamp, rolled up over time windows, expired after a retention period |
| Use when | Metrics, telemetry, call quality per second, logs you query by time |
| Avoid when | The data is mostly updated in place, or queried by id |
| Open source | TimescaleDB (a Postgres extension), InfluxDB, Prometheus, VictoriaMetrics; ClickHouse |
| Azure | Azure Data Explorer (the Kusto query language), Azure Monitor Logs / Log Analytics, Real-Time Intelligence in Microsoft Fabric |
| AWS | Amazon Timestream, Amazon CloudWatch |
| CallHub | Module 5's access log; jitter and packet loss per call per second |

## Columnar analytics and warehouses

| | |
|---|---|
| What | Data stored column by column, compressed, scanned in bulk for aggregates |
| Use when | Reports and dashboards over millions to billions of rows; questions across all tenants and months |
| Avoid when | Serving the app: single-row reads and writes are slow and expensive here |
| Open source | ClickHouse, DuckDB (embedded), Apache Druid; Parquet files plus a query engine |
| Azure | Microsoft Fabric (Warehouse, Lakehouse), Azure Databricks, Azure Synapse Analytics; Azure Data Explorer also fits here |
| AWS | Amazon Redshift, Amazon Athena over S3 |
| Others | Snowflake, Google BigQuery |
| CallHub | Minutes per tenant per month for invoices and churn analysis, copied nightly from Postgres |

## Graph

| | |
|---|---|
| What | Nodes and relationships, queried by walking paths (Cypher, Gremlin, GQL) |
| Use when | Questions are about connections many hops deep: fraud rings, recommendations, permissions, network topology |
| Avoid when | Relationships are one or two hops: a relational join or recursive CTE is enough and simpler |
| Open source | Neo4j, Memgraph, JanusGraph; Apache AGE (a Postgres extension) |
| Azure | Azure Cosmos DB for Apache Gremlin; Neo4j AuraDB on Azure |
| AWS | Amazon Neptune |
| CallHub | Numbers that call the same victims; this lab does it with one recursive SQL query |

## Vector

| | |
|---|---|
| What | Stores embeddings (lists of numbers from a model) and finds the nearest ones, usually approximately, with indexes such as HNSW |
| Use when | Semantic search, "find similar calls", retrieval for AI assistants (RAG), recommendations |
| Avoid when | Exact matches, ids, numbers, filters: use normal indexes. Vectors complement keyword search, rarely replace it |
| Open source | pgvector (Postgres), Qdrant, Milvus, Weaviate, Chroma |
| Azure | Azure AI Search (vector and hybrid), Azure Database for PostgreSQL with pgvector, Azure Cosmos DB vector search, MongoDB Atlas Vector Search |
| AWS | Amazon OpenSearch Service, Aurora and RDS with pgvector |
| CallHub | "Calls like this one", even when customers use different words |

## Object storage

| | |
|---|---|
| What | Files (objects) by name, practically unlimited, cheap, durable, read over HTTP |
| Use when | Recordings, exports, backups (module 10), data-lake files (Parquet) |
| Avoid when | Small records you update often, or anything needing queries: keep metadata in a database, the bytes here |
| Open source | MinIO, Ceph |
| Azure | Azure Blob Storage; Azure Data Lake Storage Gen2 for analytics |
| AWS | Amazon S3 |
| CallHub | Call recordings, with the recording's id and path stored in Postgres |

## Embedded

| | |
|---|---|
| What | A database library inside your program: no server, one file |
| Use when | Apps, devices, tests, tools, single-machine services, analytics on a laptop |
| Avoid when | Many machines must write to the same data |
| Examples | SQLite (CallHub), DuckDB (analytics), RocksDB (key-value), LMDB |
| CallHub | The whole starter app, on purpose (module 10) |

## Cost and operations: the questions to ask on Azure

- **Pricing model:** provisioned (you pay per hour for a size, as with Azure Database for PostgreSQL Flexible Server), serverless (you pay per use), or request units (Cosmos DB charges in RU/s). A quiet database on a provisioned tier still costs money every hour.
- **Free offers:** Azure has free allowances for some database services, such as a Cosmos DB free tier and limited free offers for Azure SQL Database and PostgreSQL on new accounts. Read the current terms before you rely on one.
- **Delete what you build:** every Azure lab in this course ends with deleting its resource group. A forgotten database is the most common surprise bill.
- **Backups and regions:** which are included, how long they are kept, and what a restore takes (module 10's RPO and RTO).
- **Networking:** private endpoints, firewalls, and who can reach the database at all (module 18).
