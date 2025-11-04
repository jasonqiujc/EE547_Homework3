#!/usr/bin/env python3
"""
Query ArXiv papers from DynamoDB
Implements 5 access patterns using main table and GSIs
"""
import boto3
import json
import sys
import argparse
import time
from boto3.dynamodb.conditions import Key, Attr


def get_dynamodb_table(table_name, region='us-east-1'):
    dynamodb = boto3.resource('dynamodb', region_name=region)
    return dynamodb.Table(table_name)


def query_recent_in_category(table_name, category, limit=20, region='us-east-1'):

    table = get_dynamodb_table(table_name, region)
    
    response = table.query(
        KeyConditionExpression=Key('PK').eq(f'CATEGORY#{category}'),
        ScanIndexForward=False,
        Limit=limit
    )
    
    return response['Items']


def query_papers_by_author(table_name, author_name, region='us-east-1'):

    table = get_dynamodb_table(table_name, region)
    
    response = table.query(
        IndexName='AuthorIndex',
        KeyConditionExpression=Key('GSI1PK').eq(f'AUTHOR#{author_name}')
    )
    
    return response['Items']


def get_paper_by_id(table_name, arxiv_id, region='us-east-1'):

    table = get_dynamodb_table(table_name, region)
    
    response = table.query(
        IndexName='PaperIdIndex',
        KeyConditionExpression=Key('GSI2PK').eq(f'PAPER#{arxiv_id}')
    )
    
    return response['Items'][0] if response['Items'] else None


def query_papers_in_date_range(table_name, category, start_date, end_date, region='us-east-1'):

    table = get_dynamodb_table(table_name, region)
    
    response = table.query(
        KeyConditionExpression=(
            Key('PK').eq(f'CATEGORY#{category}') &
            Key('SK').between(f'{start_date}#', f'{end_date}#zzzzzzz')
        )
    )
    
    return response['Items']


def query_papers_by_keyword(table_name, keyword, limit=20, region='us-east-1'):

    table = get_dynamodb_table(table_name, region)
    
    response = table.query(
        IndexName='KeywordIndex',
        KeyConditionExpression=Key('GSI3PK').eq(f'KEYWORD#{keyword.lower()}'),
        ScanIndexForward=False,  # Most recent first
        Limit=limit
    )
    
    return response['Items']


def format_output(query_type, parameters, results, execution_time_ms):

    output = {
        'query_type': query_type,
        'parameters': parameters,
        'results': results,
        'count': len(results),
        'execution_time_ms': execution_time_ms
    }
    return json.dumps(output, indent=2, default=str)


def main():
    parser = argparse.ArgumentParser(
        description='Query ArXiv papers from DynamoDB',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s recent cs.LG --limit 5
  %(prog)s author "Thomas G. Dietterich"
  %(prog)s get 9905014v1
  %(prog)s daterange cs.LG 1999-01-01 1999-12-31
  %(prog)s keyword learning --limit 10
        """
    )
    
    # Subcommands
    subparsers = parser.add_subparsers(dest='command', help='Query command')
    

    recent_parser = subparsers.add_parser('recent', help='Get recent papers in category')
    recent_parser.add_argument('category', help='Category (e.g., cs.LG)')
    recent_parser.add_argument('--limit', type=int, default=20, help='Number of papers (default: 20)')
    recent_parser.add_argument('--table', default='arxiv-papers', help='DynamoDB table name')
    recent_parser.add_argument('--region', default='us-east-1', help='AWS region')
    

    author_parser = subparsers.add_parser('author', help='Get papers by author')
    author_parser.add_argument('author_name', help='Author name')
    author_parser.add_argument('--table', default='arxiv-papers', help='DynamoDB table name')
    author_parser.add_argument('--region', default='us-east-1', help='AWS region')
    
    # Query 3: Get paper by ID
    get_parser = subparsers.add_parser('get', help='Get paper by ArXiv ID')
    get_parser.add_argument('arxiv_id', help='ArXiv ID (e.g., 9905014v1)')
    get_parser.add_argument('--table', default='arxiv-papers', help='DynamoDB table name')
    get_parser.add_argument('--region', default='us-east-1', help='AWS region')
    

    daterange_parser = subparsers.add_parser('daterange', help='Get papers in date range')
    daterange_parser.add_argument('category', help='Category (e.g., cs.LG)')
    daterange_parser.add_argument('start_date', help='Start date (YYYY-MM-DD)')
    daterange_parser.add_argument('end_date', help='End date (YYYY-MM-DD)')
    daterange_parser.add_argument('--table', default='arxiv-papers', help='DynamoDB table name')
    daterange_parser.add_argument('--region', default='us-east-1', help='AWS region')
    

    keyword_parser = subparsers.add_parser('keyword', help='Get papers by keyword')
    keyword_parser.add_argument('keyword', help='Keyword to search')
    keyword_parser.add_argument('--limit', type=int, default=20, help='Number of papers (default: 20)')
    keyword_parser.add_argument('--table', default='arxiv-papers', help='DynamoDB table name')
    keyword_parser.add_argument('--region', default='us-east-1', help='AWS region')
    
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        sys.exit(1)
    
    try:
        start_time = time.time()
        
        if args.command == 'recent':
            results = query_recent_in_category(
                args.table, args.category, args.limit, args.region
            )
            parameters = {
                'category': args.category,
                'limit': args.limit
            }
            query_type = 'recent_in_category'
        
        elif args.command == 'author':
            results = query_papers_by_author(
                args.table, args.author_name, args.region
            )
            parameters = {
                'author_name': args.author_name
            }
            query_type = 'papers_by_author'
        
        elif args.command == 'get':
            result = get_paper_by_id(
                args.table, args.arxiv_id, args.region
            )
            results = [result] if result else []
            parameters = {
                'arxiv_id': args.arxiv_id
            }
            query_type = 'paper_by_id'
        
        elif args.command == 'daterange':
            results = query_papers_in_date_range(
                args.table, args.category, args.start_date, args.end_date, args.region
            )
            parameters = {
                'category': args.category,
                'start_date': args.start_date,
                'end_date': args.end_date
            }
            query_type = 'papers_in_date_range'
        
        elif args.command == 'keyword':
            results = query_papers_by_keyword(
                args.table, args.keyword, args.limit, args.region
            )
            parameters = {
                'keyword': args.keyword,
                'limit': args.limit
            }
            query_type = 'papers_by_keyword'
        
        execution_time_ms = int((time.time() - start_time) * 1000)
        

        print(format_output(query_type, parameters, results, execution_time_ms))
        
    except Exception as e:
        error_output = {
            'error': str(e),
            'query_type': args.command if hasattr(args, 'command') else 'unknown'
        }
        print(json.dumps(error_output, indent=2), file=sys.stderr)
        sys.exit(1)


if __name__ == '__main__':
    main()