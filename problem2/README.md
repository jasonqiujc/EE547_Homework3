Schema Design Decisions:

Why did you choose your partition key structure?
Most frequent query → “show me recent ML papers”.
Categories distribute evenly → avoid hot partitions.
Sort key embeds date → supports chronological ordering.

How many GSIs did you create and why?
Three. Because each supports a distinct access pattern that the main table cannot serve efficiently.

What denormalization trade-offs did you make?
Each paper is denormalized into multiple items. On average, one paper produces about fifteen DynamoDB items due to multiple authors, categories, and extracted keywords.
This denormalization increases storage usage and write complexity but provides fast, single-query access for each access pattern.

Denormalization Analysis:
Average number of DynamoDB items per paper
For ten papers, around 150 items were created, giving an average of fifteen items per paper.

Storage multiplication factor
The storage multiplication factor is approximately 15×, meaning each paper results in fifteen total DynamoDB items.

Which access patterns caused the most duplication?
Keyword search caused the most duplication since each paper generates around ten keyword items.
Author lookup caused the next largest duplication because most papers have multiple authors.
Category browsing added some duplication but much less compared to keywords and authors.

Query Limitations:
What queries are NOT efficiently supported by your schema?
Several queries are not efficiently supported under this schema:
Counting total papers by author – requires fetching all items for that author and deduplicating them in the application since DynamoDB does not support COUNT DISTINCT.
Finding the most cited papers globally – needs global sorting, which DynamoDB cannot perform without a full table scan.
Querying papers that belong to multiple categories – must query each partition separately and intersect results in the application.
Calculating the average number of papers per year – DynamoDB lacks aggregation functions like SUM or AVG.
Analyzing co-authorship networks – graph relationships cannot be represented efficiently in a key-value schema.

Examples: “Count total papers by author”, “Most cited papers globally”
Why are these difficult in DynamoDB?
DynamoDB does not support joins, aggregations, or complex filtering conditions. It only allows key-based queries on defined access patterns. Global sorting and aggregation require scanning all partitions, which is inefficient.

When to Use DynamoDB:
Based on this exercise, when would you choose DynamoDB over PostgreSQL?
DynamoDB should be used when access patterns are known in advance, queries are key-based, and applications require very high scalability and low latency. It is suitable for workloads that need high read throughput, predictable access, and minimal joins or aggregations.
PostgreSQL is preferable when queries are ad hoc, complex joins or aggregations are needed, or strong transactional consistency is required.

What are the key trade-offs?
DynamoDB offers massive horizontal scalability, predictable low latency, and serverless management, but sacrifices query flexibility and aggregation capabilities.
PostgreSQL provides rich query support, relationships, and analytics but scales vertically and can have higher latency.
For the ArXiv paper system, DynamoDB is ideal for large-scale browsing and API performance, while PostgreSQL is better for research analytics such as citation and co-authorship networks.

EC2 Deployment:
Your EC2 instance public IP
54.183.184.239

IAM role ARN used
arn:aws:iam::392186013617:role/EC2-DynamoDB-Access-Role


Any challenges encountered during deployment
I needed to open port 8080 in the EC2 security group to allow HTTP access.
Initially, the IAM role lacked GetItem permission, causing access errors until corrected.
I had to install boto3 and dependencies on EC2 using pip3 install -r requirements.txt.
To keep the server running after logout, I used “nohup python3 api_server.py 8080 &”.