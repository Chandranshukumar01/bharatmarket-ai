#!/usr/bin/env python3
"""
Apply BEHAVIOR_IDs to all test files and update BEHAVIOR_REGISTRY.json
"""

import os
import re
import json
from pathlib import Path
from datetime import datetime

BASE_PATH = 'e:/MBA CSE project/bharatmarket-ai'
REGISTRY_PATH = f'{BASE_PATH}/memory/test/BEHAVIOR_REGISTRY.json'
INVENTORY_PATH = f'{BASE_PATH}/test_inventory.json'

# Directories to scan with their prefixes
DIRECTORIES = {
    'tests/unit/governance': 'GOV',
    'tests/unit/interface/api': 'INT_API',
    'tests/unit/interface/services': 'INT_SVC',
    'tests/unit/search': 'SRCH',
    'tests/unit/segmentation': 'SEG',
    'tests/unit/services': 'SVC',
    'tests/unit/persistence': 'PERS',
    'tests/unit/observability': 'OBS',
    'tests/unit/prediction': 'PRED',
    'tests/unit/property': 'PROP',
    'tests/unit/quality_control': 'QC',
    'tests/unit/domain/ai/vector_store': 'VECTOR',
    'tests/unit/domain/communication': 'COMM',
    'tests/unit/concurrency': 'CONC',
}

# Additional unmapped files to process
ADDITIONAL_FILES = {
    'tests/unit/domain/test_ab_testing.py': 'ABTEST',
    'tests/unit/domain/test_auth_service.py': 'AUTH',
    'tests/unit/domain/test_background_tasks.py': 'BG_TASK',
    'tests/unit/domain/test_batch_processor.py': 'BATCH',
    'tests/unit/domain/test_chaos_controller.py': 'CHAOS',
    'tests/unit/domain/test_checkpointer.py': 'CHECK',
    'tests/unit/domain/test_circuit_breaker.py': 'CIRCUIT',
    'tests/unit/domain/test_config_loader.py': 'CONFIG',
    'tests/unit/domain/test_constants.py': 'CONST',
    'tests/unit/domain/test_data_quality.py': 'DATA_QUAL',
    'tests/unit/domain/test_idempotency.py': 'IDEMP',
    'tests/unit/domain/test_prediction_service.py': 'PRED_SVC',
    'tests/unit/domain/test_quality_judge.py': 'QUAL_JUDGE',
    'tests/unit/domain/test_secrets.py': 'SEC',
    'tests/architecture/test_layer_boundaries.py': 'ARCH',
    'tests/unit/db/repositories/test_campaign_repository_failure_modes.py': 'DB_CAMPAIGN',
    'tests/unit/db/repositories/test_grievance_repository_failure_modes.py': 'DB_GRIEVANCE',
    'tests/unit/core/cache/test_prediction.py': 'CORE_PRED',
    'tests/unit/core/test_factory_patterns.py': 'CORE_FACTORY',
    'apps/backend/tests/test_api_boundary.py': 'API_BOUNDARY',
    'apps/backend/tests/test_cache_tiers.py': 'CACHE_TIER',
    'apps/backend/tests/test_competitive_intelligence.py': 'COMP_INTEL',
    'apps/backend/tests/test_persistence.py': 'PERSIST',
    'apps/backend/tests/test_persistence_comprehensive.py': 'PERSIST_COMP',
    'apps/backend/tests/test_persistence_extra.py': 'PERSIST_EXTRA',
    'apps/backend/tests/test_prediction_cache.py': 'PRED_CACHE',
    'apps/backend/tests/test_self_healing_extra.py': 'SELF_HEAL_EXTRA',
    'apps/backend/tests/campaign/test_adapter.py': 'CAMP_ADAPTER',
    'apps/backend/tests/campaign/test_analyzer.py': 'CAMP_ANALYZER',
    'apps/backend/tests/campaign/test_finalizer.py': 'CAMP_FINALIZER',
    'apps/backend/tests/campaign/test_generator.py': 'CAMP_GENERATOR',
    'apps/backend/tests/campaign/test_validator.py': 'CAMP_VALIDATOR',
}

def load_registry():
    """Load the current behavior registry."""
    with open(REGISTRY_PATH, 'r') as f:
        return json.load(f)

def save_registry(registry):
    """Save the updated behavior registry."""
    with open(REGISTRY_PATH, 'w') as f:
        json.dump(registry, f, indent=2)

def get_next_sequence_number(prefix, registry):
    """Get the next sequence number for a given prefix."""
    max_num = 0
    for behavior in registry['behaviors'].values():
        bid = behavior.get('behavior_id', '')
        if bid.startswith(prefix + '_'):
            try:
                num = int(bid.split('_')[-1])
                max_num = max(max_num, num)
            except:
                pass
    return max_num + 1

def generate_behavior_id(prefix, seq):
    """Generate a behavior ID."""
    return f"{prefix}_{seq:03d}"

def extract_behavior_from_docstring(docstring):
    """Extract behavior description from docstring."""
    if not docstring:
        return "Behavior to be documented"
    
    # Clean up the docstring
    lines = docstring.strip().split('\n')
    first_line = lines[0].strip()
    
    # Remove common prefixes
    prefixes_to_remove = [
        'Test that ', 'Tests ', 'Test ', 'Verify ', 'Verifies ',
        'Check ', 'Checks ', 'Ensure ', 'Ensures ',
    ]
    for prefix in prefixes_to_remove:
        if first_line.startswith(prefix):
            first_line = first_line[len(prefix):]
    
    return first_line or "Behavior to be documented"

def update_test_file(filepath, prefix, start_seq, registry_behaviors):
    """
    Update a test file with BEHAVIOR_IDs in docstrings.
    Returns list of (behavior_id, test_function, description) tuples.
    """
    with open(filepath, 'r', encoding='utf-8') as f:
        content = f.read()
    
    original_content = content
    behaviors_added = []
    seq = start_seq
    
    # Pattern to find test functions
    # Match: def test_name(self, ...): or def test_name(...):
    pattern = r'((?:\n|^)(?:    |\t)*)def (test_\w+)\(([^)]*)\):\s*\n\s*(?:(?:"""|\'\'\')([^"]*?)(?:"""|\'\'\')|"([^"]*)"|\'([^\']*)\')?'
    
    # Simpler approach: find all test function definitions
    lines = content.split('\n')
    new_lines = []
    i = 0
    current_seq = start_seq
    
    while i < len(lines):
        line = lines[i]
        
        # Check if this is a test function definition
        match = re.match(r'^(\s*)def (test_\w+)\((.*)\):\s*$', line)
        if match:
            indent = match.group(1)
            test_name = match.group(2)
            
            # Look for existing docstring
            docstring = None
            docstring_lines = []
            j = i + 1
            
            if j < len(lines):
                next_line = lines[j]
                # Check for triple-quoted docstring
                if '"""' in next_line or "'''" in next_line:
                    if next_line.strip().startswith('"""') or next_line.strip().startswith("'''"):
                        # Multi-line or single-line docstring
                        if next_line.strip().count('"""') == 2 or next_line.strip().count("'''") == 2:
                            # Single line
                            docstring = next_line.strip().strip('"').strip("'")
                            docstring_lines = [next_line]
                            j += 1
                        else:
                            # Multi-line
                            docstring_lines = [next_line]
                            j += 1
                            while j < len(lines) and '"""' not in lines[j] and "'''" not in lines[j]:
                                docstring_lines.append(lines[j])
                                j += 1
                            if j < len(lines):
                                docstring_lines.append(lines[j])
                                # Extract content between quotes
                                docstring = '\n'.join([l.strip().strip('"').strip("'") for l in docstring_lines])
                                j += 1
                # Check for single-quoted docstring
                elif next_line.strip().startswith('"') and next_line.strip().endswith('"'):
                    docstring = next_line.strip().strip('"')
                    docstring_lines = [next_line]
                    j += 1
                elif next_line.strip().startswith("'") and next_line.strip().endswith("'"):
                    docstring = next_line.strip().strip("'")
                    docstring_lines = [next_line]
                    j += 1
            
            # Generate behavior ID
            behavior_id = generate_behavior_id(prefix, current_seq)
            current_seq += 1
            
            # Extract behavior description
            behavior_desc = extract_behavior_from_docstring(docstring)
            
            # Add to our list
            behaviors_added.append({
                'behavior_id': behavior_id,
                'test_function': test_name,
                'description': behavior_desc,
                'seq': current_seq - 1
            })
            
            # Create new docstring with BEHAVIOR_ID
            new_docstring = f'{indent}    """\n{indent}    BEHAVIOR_ID: {behavior_id}\n{indent}    BEHAVIOR: {behavior_desc}\n{indent}    """'
            
            # Add the function definition line
            new_lines.append(line)
            
            # Add the new docstring (replacing old one if exists)
            new_lines.append(new_docstring)
            
            # Skip old docstring lines if they exist
            i = j if docstring_lines else i + 1
            continue
        
        new_lines.append(line)
        i += 1
    
    # Write updated content
    new_content = '\n'.join(new_lines)
    
    if new_content != original_content:
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(new_content)
    
    return behaviors_added, current_seq

def create_registry_entry(behavior_id, description, test_file, test_function, domain_prefix):
    """Create a registry entry for a behavior."""
    today = datetime.now().strftime('%Y-%m-%d')
    
    # Determine domain from prefix or file path
    domain_map = {
        'GOV': 'governance',
        'INT_API': 'interface.api',
        'INT_SVC': 'interface.services',
        'SRCH': 'search',
        'SEG': 'segmentation',
        'SVC': 'services',
        'PERS': 'persistence',
        'OBS': 'observability',
        'PRED': 'prediction',
        'PROP': 'property',
        'QC': 'quality_control',
        'VECTOR': 'domain.ai.vector_store',
        'COMM': 'domain.communication',
        'CONC': 'concurrency',
        'ABTEST': 'domain.ab_testing',
        'AUTH': 'domain.auth',
        'BG_TASK': 'domain.background_tasks',
        'BATCH': 'domain.batch_processor',
        'CHAOS': 'domain.chaos',
        'CHECK': 'domain.checkpointer',
        'CIRCUIT': 'domain.circuit_breaker',
        'CONFIG': 'domain.config_loader',
        'CONST': 'domain.constants',
        'DATA_QUAL': 'domain.data_quality',
        'IDEMP': 'domain.idempotency',
        'PRED_SVC': 'domain.prediction',
        'QUAL_JUDGE': 'domain.quality_judge',
        'SEC': 'domain.secrets',
        'ARCH': 'architecture',
        'DB_CAMPAIGN': 'db.repositories.campaign',
        'DB_GRIEVANCE': 'db.repositories.grievance',
        'CORE_PRED': 'core.cache.prediction',
        'CORE_FACTORY': 'core.factory_patterns',
        'API_BOUNDARY': 'backend.api.boundary',
        'CACHE_TIER': 'backend.cache.tiers',
        'COMP_INTEL': 'backend.competitive_intelligence',
        'PERSIST': 'backend.persistence',
        'PERSIST_COMP': 'backend.persistence_comprehensive',
        'PERSIST_EXTRA': 'backend.persistence_extra',
        'PRED_CACHE': 'backend.prediction_cache',
        'SELF_HEAL_EXTRA': 'backend.self_healing_extra',
        'CAMP_ADAPTER': 'backend.campaign.adapter',
        'CAMP_ANALYZER': 'backend.campaign.analyzer',
        'CAMP_FINALIZER': 'backend.campaign.finalizer',
        'CAMP_GENERATOR': 'backend.campaign.generator',
        'CAMP_VALIDATOR': 'backend.campaign.validator',
    }
    
    domain = domain_map.get(domain_prefix, 'unknown')
    
    # Extract entity and action from test function name
    entity = test_function.replace('test_', '')
    action = 'verify'
    
    return {
        'behavior_id': behavior_id,
        'description': description,
        'domain': domain,
        'entity': entity,
        'action': action,
        'conditions': ['standard'],
        'test_file': test_file,
        'test_function': test_function,
        'layer': 'unit',
        'markers': [],
        'created_at': today,
        'last_verified': today
    }

def main():
    print("=" * 70)
    print("APPLYING BEHAVIOR_IDs TO TEST FILES")
    print("=" * 70)
    
    # Load inventory and registry
    with open(INVENTORY_PATH, 'r') as f:
        inventory = json.load(f)
    
    registry = load_registry()
    
    total_files_updated = 0
    total_behaviors_added = 0
    
    # Process each directory
    for dir_key, dir_data in inventory.items():
        prefix = dir_data['prefix']
        print(f"\n{'='*70}")
        print(f"Processing: {dir_key} (prefix: {prefix})")
        print(f"{'='*70}")
        
        # Get starting sequence number
        seq = get_next_sequence_number(prefix, registry)
        
        for filename, file_data in sorted(dir_data['files'].items()):
            filepath = file_data['path']
            rel_path = filepath.replace(BASE_PATH + '/', '').replace(BASE_PATH + '\\', '')
            
            print(f"\n  {filename}:")
            
            # Update the test file
            behaviors, seq = update_test_file(filepath, prefix, seq, registry['behaviors'])
            
            # Add to registry
            for behavior in behaviors:
                behavior_id = behavior['behavior_id']
                test_function = behavior['test_function']
                description = behavior['description']
                
                # Create registry key
                reg_key = f"{prefix.lower()}.{test_function.replace('test_', '')}"
                
                # Check if already exists
                if behavior_id in [b.get('behavior_id') for b in registry['behaviors'].values()]:
                    print(f"    - {behavior_id} already exists, skipping")
                    continue
                
                # Create entry
                entry = create_registry_entry(
                    behavior_id, description, rel_path, test_function, prefix
                )
                
                registry['behaviors'][reg_key] = entry
                
                print(f"    + {behavior_id} -> {test_function}")
                total_behaviors_added += 1
            
            total_files_updated += 1
    
    # Process additional unmapped files
    print(f"\n{'='*70}")
    print("Processing additional unmapped domain files")
    print(f"{'='*70}")
    
    for file_path, prefix in ADDITIONAL_FILES.items():
        full_path = f'{BASE_PATH}/{file_path}'
        if not os.path.exists(full_path):
            print(f"  Skipping {file_path} (not found)")
            continue
        
        print(f"\n  {file_path}:")
        
        # Get starting sequence number
        seq = get_next_sequence_number(prefix, registry)
        
        # Update the test file
        behaviors, seq = update_test_file(full_path, prefix, seq, registry['behaviors'])
        
        # Add to registry
        for behavior in behaviors:
            behavior_id = behavior['behavior_id']
            test_function = behavior['test_function']
            description = behavior['description']
            
            # Create registry key
            reg_key = f"{prefix.lower()}.{test_function.replace('test_', '')}"
            
            # Check if already exists
            if behavior_id in [b.get('behavior_id') for b in registry['behaviors'].values()]:
                print(f"    - {behavior_id} already exists, skipping")
                continue
            
            # Create entry
            entry = create_registry_entry(
                behavior_id, description, file_path, test_function, prefix
            )
            
            registry['behaviors'][reg_key] = entry
            
            print(f"    + {behavior_id} -> {test_function}")
            total_behaviors_added += 1
        
        total_files_updated += 1
    
    # Update coverage metrics
    total_mapped = len(registry['behaviors'])
    total_defined = registry.get('behavior_coverage', {}).get('total_behaviors_defined', 502)
    coverage_pct = round((total_mapped / 2774) * 100, 2)
    
    registry['behavior_coverage'] = {
        'total_behaviors_defined': total_mapped,
        'total_tests_found': 2774,
        'behaviors_mapped': total_mapped,
        'coverage_percentage': coverage_pct,
        'target_percentage': 100.0,
        'status': 'IN_PROGRESS'
    }
    
    # Save updated registry
    save_registry(registry)
    
    print(f"\n{'='*70}")
    print("SUMMARY")
    print(f"{'='*70}")
    print(f"Files updated: {total_files_updated}")
    print(f"Behaviors added: {total_behaviors_added}")
    print(f"Total behaviors in registry: {total_mapped}")
    print(f"Coverage: {coverage_pct}%")
    print(f"{'='*70}")

if __name__ == '__main__':
    main()
