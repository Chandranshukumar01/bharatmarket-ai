import json
import ast

def main():
    with open('tier2_clusters.json', 'r') as f:
        data = json.load(f)
        
    clusters = []
    for entry in data:
        for c in entry['clusters']:
            clusters.append((entry['file'], c))
            
    # Priority: number of tests, then short group name
    clusters.sort(key=lambda x: (len(x[1]['tests']), -len(x[1]['group'])), reverse=True)
    
    with open('batch1_preview.txt', 'w', encoding='utf-8') as out:
        for file_path, group in clusters[:5]:
            out.write(f"\n{'='*60}\n")
            out.write(f"FILE: {file_path} \nGROUP: {group['group']} ({len(group['tests'])} tests)\n")
            out.write(f"{'='*60}\n")
            
            source = open(file_path, encoding='utf-8').read()
            tree = ast.parse(source)
            
            for test in group['tests']:
                test_name = test['name']
                # find node
                for node in tree.body:
                    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == test_name:
                        out.write(ast.unparse(node) + "\n\n")
                        break

if __name__ == '__main__':
    main()
