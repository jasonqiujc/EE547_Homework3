#!/usr/bin/env python3
"""
Load ArXiv papers into DynamoDB with denormalization
Creates main table items and GSI items for multiple access patterns
"""
import boto3
import json
import sys
import argparse
import re
from collections import Counter
from datetime import datetime
from decimal import Decimal



STOPWORDS = {
    'the', 'a', 'an', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for',
    'of', 'with', 'by', 'from', 'up', 'about', 'into', 'through', 'during',
    'is', 'are', 'was', 'were', 'be', 'been', 'being', 'have', 'has', 'had',
    'do', 'does', 'did', 'will', 'would', 'could', 'should', 'may', 'might',
    'can', 'this', 'that', 'these', 'those', 'we', 'our', 'use', 'using',
    'based', 'approach', 'method', 'paper', 'propose', 'proposed', 'show'
}


def convert_floats_to_decimal(obj):
    """
    Recursively convert all float values to Decimal for DynamoDB.
    DynamoDB doesn't support Python float type - must use Decimal.
    """
    if isinstance(obj, list):
        return [convert_floats_to_decimal(item) for item in obj]
    elif isinstance(obj, dict):
        return {key: convert_floats_to_decimal(value) for key, value in obj.items()}
    elif isinstance(obj, float):
        return Decimal(str(obj))
    else:
        return obj


def create_table(dynamodb, table_name):
    """Create DynamoDB table with GSIs"""
    try:
        table = dynamodb.create_table(
            TableName=table_name,
            KeySchema=[
                {'AttributeName': 'PK', 'KeyType': 'HASH'},
                {'AttributeName': 'SK', 'KeyType': 'RANGE'}
            ],
            AttributeDefinitions=[
                {'AttributeName': 'PK', 'AttributeType': 'S'},
                {'AttributeName': 'SK', 'AttributeType': 'S'},
                {'AttributeName': 'GSI1PK', 'AttributeType': 'S'},
                {'AttributeName': 'GSI1SK', 'AttributeType': 'S'},
                {'AttributeName': 'GSI2PK', 'AttributeType': 'S'},
                {'AttributeName': 'GSI2SK', 'AttributeType': 'S'},
                {'AttributeName': 'GSI3PK', 'AttributeType': 'S'},
                {'AttributeName': 'GSI3SK', 'AttributeType': 'S'},
            ],
            GlobalSecondaryIndexes=[
                {
                    'IndexName': 'AuthorIndex',
                    'KeySchema': [
                        {'AttributeName': 'GSI1PK', 'KeyType': 'HASH'},
                        {'AttributeName': 'GSI1SK', 'KeyType': 'RANGE'}
                    ],
                    'Projection': {'ProjectionType': 'ALL'},
                    'ProvisionedThroughput': {
                        'ReadCapacityUnits': 5,
                        'WriteCapacityUnits': 5
                    }
                },
                {
                    'IndexName': 'PaperIdIndex',
                    'KeySchema': [
                        {'AttributeName': 'GSI2PK', 'KeyType': 'HASH'},
                        {'AttributeName': 'GSI2SK', 'KeyType': 'RANGE'}
                    ],
                    'Projection': {'ProjectionType': 'ALL'},
                    'ProvisionedThroughput': {
                        'ReadCapacityUnits': 5,
                        'WriteCapacityUnits': 5
                    }
                },
                {
                    'IndexName': 'KeywordIndex',
                    'KeySchema': [
                        {'AttributeName': 'GSI3PK', 'KeyType': 'HASH'},
                        {'AttributeName': 'GSI3SK', 'KeyType': 'RANGE'}
                    ],
                    'Projection': {'ProjectionType': 'ALL'},
                    'ProvisionedThroughput': {
                        'ReadCapacityUnits': 5,
                        'WriteCapacityUnits': 5
                    }
                }
            ],
            ProvisionedThroughput={
                'ReadCapacityUnits': 5,
                'WriteCapacityUnits': 5
            }
        )
        
        print(f"Creating DynamoDB table: {table_name}")
        print("Creating GSIs: AuthorIndex, PaperIdIndex, KeywordIndex")
        print("Waiting for table to be active...")
        table.wait_until_exists()
        print("Table created successfully!\n")
        return table
        
    except dynamodb.meta.client.exceptions.ResourceInUseException:
        print(f"Table {table_name} already exists. Using existing table.\n")
        return dynamodb.Table(table_name)


def extract_keywords(abstract, top_n=10):
    words = re.findall(r'\b[a-z]{3,}\b', abstract.lower())
    

    filtered_words = [w for w in words if w not in STOPWORDS]
    
    word_counts = Counter(filtered_words)
    

    top_keywords = [word for word, count in word_counts.most_common(top_n)]
    
    return top_keywords


def create_items_for_paper(paper):
    """Create denormalized DynamoDB items for a single paper"""
    items = []
    
    arxiv_id = paper['arxiv_id']
    published_date = paper['published'][:10]
    

    common_attrs = {
        'arxiv_id': arxiv_id,
        'title': paper['title'],
        'authors': paper['authors'],
        'abstract': paper['abstract'],
        'categories': paper['categories'],
        'published': paper['published'],
        'updated': paper['updated']
    }
    

    if 'abstract_stats' in paper:
        common_attrs['abstract_stats'] = convert_floats_to_decimal(paper['abstract_stats'])

    keywords = extract_keywords(paper['abstract'], top_n=10)
    common_attrs['keywords'] = keywords

    for category in paper['categories']:
        item = {
            'PK': f'CATEGORY#{category}',
            'SK': f'{published_date}#{arxiv_id}',
            'GSI1PK': 'N/A',
            'GSI1SK': 'N/A',
            'GSI2PK': f'PAPER#{arxiv_id}',
            'GSI2SK': arxiv_id,
            'GSI3PK': 'N/A',
            'GSI3SK': 'N/A',
            **common_attrs
        }
        items.append(item)
    

    for author in paper['authors']:
        item = {
            'PK': f'AUTHOR#{author}',
            'SK': f'{published_date}#{arxiv_id}',
            'GSI1PK': f'AUTHOR#{author}',
            'GSI1SK': published_date,
            'GSI2PK': f'PAPER#{arxiv_id}',
            'GSI2SK': arxiv_id,
            'GSI3PK': 'N/A',
            'GSI3SK': 'N/A',
            **common_attrs
        }
        items.append(item)
    

    for keyword in keywords:
        item = {
            'PK': f'KEYWORD#{keyword}',
            'SK': f'{published_date}#{arxiv_id}',
            'GSI1PK': 'N/A',
            'GSI1SK': 'N/A',
            'GSI2PK': f'PAPER#{arxiv_id}',
            'GSI2SK': arxiv_id,
            'GSI3PK': f'KEYWORD#{keyword}',
            'GSI3SK': published_date,
            **common_attrs
        }
        items.append(item)
    
    return items


def batch_write_items(table, items):
    """Write items to DynamoDB in batches of 25"""
    with table.batch_writer() as batch:
        for item in items:
            batch.put_item(Item=item)


def load_papers(papers_json_path, table_name, region='us-east-1'):
    """Load papers from JSON file into DynamoDB"""
    dynamodb = boto3.resource('dynamodb', region_name=region)
    
    table = create_table(dynamodb, table_name)
    
    print(f"Loading papers from {papers_json_path}...")
    with open(papers_json_path, 'r') as f:
        papers = json.load(f)
    
    print(f"Found {len(papers)} papers")
    print("Extracting keywords from abstracts...\n")
    
    all_items = []
    category_count = 0
    author_count = 0
    keyword_count = 0
    paper_id_count = 0
    
    for paper in papers:
        items = create_items_for_paper(paper)
        all_items.extend(items)
        
        category_count += len(paper['categories'])
        author_count += len(paper['authors'])
        keyword_count += 10 
    
    paper_id_count = len(papers)
    

    print(f"Writing {len(all_items)} items to DynamoDB...")
    batch_write_items(table, all_items)
    

    print(f"\nLoaded {len(papers)} papers")
    print(f"Created {len(all_items)} DynamoDB items (denormalized)")
    print(f"Denormalization factor: {len(all_items) / len(papers):.1f}x")
    print(f"\nStorage breakdown:")
    print(f"  - Category items: {category_count} ({category_count / len(papers):.1f} per paper avg)")
    print(f"  - Author items: {author_count} ({author_count / len(papers):.1f} per paper avg)")
    print(f"  - Keyword items: {keyword_count} ({keyword_count / len(papers):.1f} per paper avg)")
    print(f"  - Paper ID items: {paper_id_count} ({paper_id_count / len(papers):.1f} per paper)")


def main():
    parser = argparse.ArgumentParser(
        description='Load ArXiv papers into DynamoDB',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Example:
  %(prog)s papers.json arxiv-papers --region us-east-1
        """
    )
    
    parser.add_argument('papers_json_path', help='Path to papers.json file')
    parser.add_argument('table_name', help='DynamoDB table name')
    parser.add_argument('--region', default='us-east-1', help='AWS region (default: us-east-1)')
    
    args = parser.parse_args()
    
    try:
        load_papers(args.papers_json_path, args.table_name, args.region)
        print("\n✓ Data loading complete!")
        
    except FileNotFoundError:
        print(f"Error: File '{args.papers_json_path}' not found", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == '__main__':
    main()