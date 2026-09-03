# Distributed Systems — Short Q&A

## 1. What is a distributed system?

A distributed system is a system where multiple computers (nodes) work together to perform tasks and appear as one system to users.

---

## 2. Why are distributed joins expensive in Spark?

Because matching data may be stored on different workers. Spark may need to move data across the network using a **shuffle**, which requires network communication, serialization, memory, and sometimes disk.

**Memory:** Join → Data moves → Shuffle → Expensive.

---

## 3. What is horizontal scaling?

Horizontal scaling means **adding more machines** to handle increased workload.

Example:

```text
1 server → 4 servers
4. What is sharding?

Sharding means splitting data into smaller pieces and distributing those pieces across different machines.

Memory: Sharding = Divide.

5. What is replication?

Replication means keeping copies of the same data on multiple machines.

It improves availability and can help with read scaling.

Memory: Replication = Copy.

6. What is eventual consistency?

Eventual consistency means different replicas may temporarily have different values, but they are expected to converge to the same value later.

7. What is a document database?

A document database stores data as JSON-like documents rather than traditional rows and columns.

Example:

{
  "name": "Krish",
  "age": 21,
  "city": "Coimbatore"
}

Example: MongoDB.

8. What is a key-value database?

A key-value database stores information using a simple:

KEY → VALUE

relationship.

Example:

user_101 → Krish

Example: Redis.

9. What is a column-family database?

A column-family database is a NoSQL database designed for large-scale distributed data and high-throughput workloads.

Example: Apache Cassandra.

10. What is a graph database?

A graph database stores entities as nodes and relationships as edges.

Example:

Krish ──FRIENDS_WITH──> Rahul

It is useful when relationships between data are important.

Example: Neo4j.

Quick Memory Sheet
Distributed Join → Shuffle → Expensive

Horizontal Scaling → Add machines
Sharding          → Divide data
Replication       → Copy data
Eventual Consistency → Replicas converge later

Document      → MongoDB
Key-Value     → Redis
Column-Family → Cassandra
Graph         → Neo4j

