Name: Jiachun Qiu
Email: jiachunq@usc.edu
Follow the same steps as the homework specification
```markdown
**AWS Region Used:** us-west-1

Problem 1: PostgreSQL Transit Database
Key Decisions
Hybrid Keys
Surrogate keys (lines, stops): Fast JOINs, but need lookup by name
Natural key (trips): Meaningful, but can't change easily
Full Normalization (3NF)
Pros: No redundancy, easy updates
Cons: Requires JOINs for queries
CASCADE Deletions
Pros: Auto cleanup
Cons: Risk of accidental data loss
Many Constraints (11 total)
Pros: Data quality guaranteed
Cons: Slower writes

Problem 2: DynamoDB Paper Discovery
Key Decisions
Category as Partition Key
Pros: Natural browsing, even distribution
Cons: Can't query across categories
15x Denormalization
Pros: Fast reads, single query
Cons: 15x storage, complex writes
Three GSIs
Pros: Cover all access patterns
Cons: Eventual consistency, extra cost
10 Keywords Per Paper
Pros: Rich search
Cons: 67% of storage