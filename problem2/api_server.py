#!/usr/bin/env python3

import http.server
import json
import sys
import argparse
import time
from urllib.parse import urlparse, parse_qs
import boto3
from boto3.dynamodb.conditions import Key


class ArXivAPIHandler(http.server.BaseHTTPRequestHandler):

    
    # Class variables set by server using us-west-1 region
    table_name = 'arxiv-papers'
    region = 'us-west-1'
    dynamodb = None
    
    def log_message(self, format, *args):

        sys.stdout.write("%s - - [%s] %s\n" %
                        (self.client_address[0],
                         self.log_date_time_string(),
                         format % args))
    
    def send_json_response(self, data, status=200):
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Access-Control-Allow-Origin', '*')
        self.end_headers()
        self.wfile.write(json.dumps(data, default=str).encode('utf-8'))
    
    def send_error_response(self, message, status=500):
        self.send_json_response({'error': message}, status)
    
    def get_table(self):
        if not ArXivAPIHandler.dynamodb:
            ArXivAPIHandler.dynamodb = boto3.resource('dynamodb', region_name=self.region)
        return ArXivAPIHandler.dynamodb.Table(self.table_name)

    
    def do_GET(self):
        try:
            parsed_url = urlparse(self.path)
            path = parsed_url.path
            query_params = parse_qs(parsed_url.query)
            
            start_time = time.time()
            
            if path.startswith('/papers/recent'):
                self.handle_recent_papers(query_params)
            
            elif path.startswith('/papers/author/'):
                author_name = path.split('/papers/author/')[-1]
                self.handle_author_papers(author_name)
            
            elif path.startswith('/papers/keyword/'):
                keyword = path.split('/papers/keyword/')[-1]
                self.handle_keyword_papers(keyword, query_params)
            
            elif path.startswith('/papers/search'):
                self.handle_search_papers(query_params)
            
            elif path.startswith('/papers/') and path.count('/') == 2:
                arxiv_id = path.split('/papers/')[-1]
                self.handle_get_paper(arxiv_id)
            
            elif path == '/' or path == '/health':
                self.send_json_response({
                    'status': 'healthy',
                    'service': 'ArXiv Paper Discovery API',
                    'endpoints': [
                        '/papers/recent?category=CATEGORY&limit=LIMIT',
                        '/papers/author/AUTHOR_NAME',
                        '/papers/ARXIV_ID',
                        '/papers/search?category=CATEGORY&start=DATE&end=DATE',
                        '/papers/keyword/KEYWORD?limit=LIMIT'
                    ]
                })
            
            else:
                self.send_error_response('Endpoint not found', 404)
        
        except Exception as e:
            self.send_error_response(str(e), 500)
    
    def handle_recent_papers(self, query_params):
        category = query_params.get('category', ['cs.LG'])[0]
        limit = int(query_params.get('limit', ['20'])[0])
        
        table = self.get_table()
        response = table.query(
            KeyConditionExpression=Key('PK').eq(f'CATEGORY#{category}'),
            ScanIndexForward=False,
            Limit=limit
        )
        
        papers = response['Items']
        self.send_json_response({
            'category': category,
            'papers': papers,
            'count': len(papers)
        })
    
    def handle_author_papers(self, author_name):
        table = self.get_table()
        response = table.query(
            IndexName='AuthorIndex',
            KeyConditionExpression=Key('GSI1PK').eq(f'AUTHOR#{author_name}')
        )
        
        papers = response['Items']
        self.send_json_response({
            'author': author_name,
            'papers': papers,
            'count': len(papers)
        })
    
    def handle_get_paper(self, arxiv_id):
        table = self.get_table()
        response = table.query(
            IndexName='PaperIdIndex',
            KeyConditionExpression=Key('GSI2PK').eq(f'PAPER#{arxiv_id}')
        )
        
        if response['Items']:
            self.send_json_response(response['Items'][0])
        else:
            self.send_error_response('Paper not found', 404)
    
    def handle_search_papers(self, query_params):
        category = query_params.get('category', ['cs.LG'])[0]
        start_date = query_params.get('start', ['1900-01-01'])[0]
        end_date = query_params.get('end', ['2100-12-31'])[0]
        
        table = self.get_table()
        response = table.query(
            KeyConditionExpression=(
                Key('PK').eq(f'CATEGORY#{category}') &
                Key('SK').between(f'{start_date}#', f'{end_date}#zzzzzzz')
            )
        )
        
        papers = response['Items']
        self.send_json_response({
            'category': category,
            'date_range': {
                'start': start_date,
                'end': end_date
            },
            'papers': papers,
            'count': len(papers)
        })
    
    def handle_keyword_papers(self, keyword, query_params):
        limit = int(query_params.get('limit', ['20'])[0])
        
        table = self.get_table()
        response = table.query(
            IndexName='KeywordIndex',
            KeyConditionExpression=Key('GSI3PK').eq(f'KEYWORD#{keyword.lower()}'),
            ScanIndexForward=False,
            Limit=limit
        )
        
        papers = response['Items']
        self.send_json_response({
            'keyword': keyword,
            'papers': papers,
            'count': len(papers)
        })


def run_server(port, table_name, region):
    ArXivAPIHandler.table_name = table_name
    ArXivAPIHandler.region = region
    
    server_address = ('', port)
    httpd = http.server.HTTPServer(server_address, ArXivAPIHandler)
    
    print(f"ArXiv Paper Discovery API Server")
    print(f"Starting server on port {port}...")
    print(f"DynamoDB table: {table_name}")
    print(f"AWS region: {region}")
    print(f"\nEndpoints:")
    print(f"  GET  /papers/recent?category=CATEGORY&limit=LIMIT")
    print(f"  GET  /papers/author/AUTHOR_NAME")
    print(f"  GET  /papers/ARXIV_ID")
    print(f"  GET  /papers/search?category=CATEGORY&start=DATE&end=DATE")
    print(f"  GET  /papers/keyword/KEYWORD?limit=LIMIT")
    print(f"\nPress Ctrl+C to stop the server")
    print("=" * 60)
    
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down server...")
        httpd.shutdown()


def main():
    parser = argparse.ArgumentParser(description='ArXiv Paper Discovery API Server')
    parser.add_argument('port', type=int, nargs='?', default=8080,
                       help='Port number (default: 8080)')
    parser.add_argument('--table', default='arxiv-papers',
                       help='DynamoDB table name (default: arxiv-papers)')
    parser.add_argument('--region', default='us-west-1',
                       help='AWS region (default: us-west-1)')
    
    args = parser.parse_args()
    
    run_server(args.port, args.table, args.region)


if __name__ == '__main__':
    main()