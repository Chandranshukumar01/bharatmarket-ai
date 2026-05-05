#!/usr/bin/env python3
"""
Mutation Testing Setup - Step 3 of 4
===================================

Unlocks the missing dimension: Test Effectiveness

Options for Windows (mutmut requires WSL):
1. mutatest - Pure Python, works on Windows
2. mutpy - Alternative mutation testing tool
3. WSL setup guide for native mutmut

Usage:
    python scripts/setup_mutation_testing.py --check      # Check available tools
    python scripts/setup_mutation_testing.py --install    # Install mutatest
    python scripts/setup_mutation_testing.py --run        # Run mutation test
    python scripts/setup_mutation_testing.py --run --target=auth_service.py

Execution Order (non-negotiable):
1. Auto-Sync Registry (DONE) - eliminate drift
2. Existence Validator (DONE) - enforce truth
3. Mutation Testing Setup (THIS FILE) - measure effectiveness
4. Continuous Truth Engine (NEXT) - automate all layers
"""

import subprocess
import sys
import os
from pathlib import Path
import argparse


def check_tool_availability():
    """Check which mutation testing tools are available."""
    print("=" * 60)
    print("MUTATION TESTING TOOL CHECK")
    print("=" * 60)
    
    tools = {
        "mutmut": "mutmut --version",
        "mutatest": "python -m mutatest --version", 
        "mutpy": "python -m mutpy --version"
    }
    
    available = []
    
    for tool, check_cmd in tools.items():
        print(f"\nChecking {tool}...")
        try:
            result = subprocess.run(
                check_cmd.split(),
                capture_output=True,
                text=True,
                timeout=5
            )
            if result.returncode == 0:
                print(f"  [AVAILABLE] {tool}")
                print(f"  {result.stdout.strip()}")
                available.append(tool)
            else:
                print(f"  [NOT FOUND] {tool}")
        except Exception as e:
            print(f"  [NOT FOUND] {tool} - {e}")
    
    print(f"\n{'=' * 60}")
    if available:
        print(f"Available tools: {', '.join(available)}")
        print(f"Recommended: mutatest (pure Python, Windows compatible)")
    else:
        print("No mutation tools found. Run with --install to set up.")
    print("=" * 60)
    
    return available


def install_mutatest():
    """Install mutatest - the Windows-compatible mutation tester."""
    print("\n[INSTALL] Installing mutatest...")
    print("  This is a pure Python mutation testing tool")
    print("  It works natively on Windows (no WSL needed)")
    
    try:
        result = subprocess.run(
            [sys.executable, "-m", "pip", "install", "mutatest"],
            capture_output=True,
            text=True,
            timeout=60
        )
        if result.returncode == 0:
            print("  [SUCCESS] mutatest installed")
            return True
        else:
            print(f"  [ERROR] Installation failed: {result.stderr}")
            return False
    except Exception as e:
        print(f"  [ERROR] {e}")
        return False


def run_mutatest(target_file=None, target_dir="apps/backend/domain"):
    """Run mutation testing with mutatest."""
    print("\n" + "=" * 60)
    print("RUNNING MUTATION TESTS")
    print("=" * 60)
    
    # Default to auth_service if no target specified
    if target_file is None:
        target_file = "auth_service.py"
    
    target_path = Path(target_dir) / target_file
    
    if not target_path.exists():
        print(f"[ERROR] Target file not found: {target_path}")
        return False
    
    print(f"\nTarget: {target_path}")
    print(f"This will:")
    print(f"  1. Generate mutants (modified versions of the code)")
    print(f"  2. Run tests against each mutant")
    print(f"  3. Report which mutants survived (weak tests)")
    print()
    
    # Build mutatest command
    # mutatest runs mutations and checks if tests catch them
    cmd = [
        sys.executable, "-m", "mutatest",
        "-t", str(target_path),           # Target file
        "-n", "10",                        # Number of mutations to run
        "-m", "y",                         # Output YAML report
        "-o", "mutation_report.yaml"       # Output file
    ]
    
    print(f"Command: {' '.join(cmd)}")
    print("\n[RUNNING] This may take several minutes...")
    
    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=300  # 5 minute timeout
        )
        
        print(f"\nReturn code: {result.returncode}")
        
        if result.stdout:
            print("\n[OUTPUT]")
            print(result.stdout[-2000:])  # Last 2000 chars
        
        if result.stderr:
            print("\n[STDERR]")
            print(result.stderr[-1000:])
        
        # Check for results
        report_path = Path("mutation_report.yaml")
        if report_path.exists():
            print(f"\n[SUCCESS] Report generated: {report_path}")
            with open(report_path) as f:
                content = f.read()
                # Parse key metrics
                if "survived" in content.lower():
                    print("\n[ANALYSIS] Some mutants survived - tests need strengthening")
                if "killed" in content.lower():
                    print("[ANALYSIS] Some mutants killed - tests are effective")
            return True
        else:
            print("\n[WARNING] No report file generated")
            return False
            
    except subprocess.TimeoutExpired:
        print("\n[TIMEOUT] Mutation testing took too long (>5 minutes)")
        return False
    except Exception as e:
        print(f"\n[ERROR] {e}")
        return False


def create_summary():
    """Create a summary of mutation testing results."""
    print("\n" + "=" * 60)
    print("MUTATION TESTING SUMMARY")
    print("=" * 60)
    
    report_path = Path("mutation_report.yaml")
    
    if not report_path.exists():
        print("\n[STATUS] No mutation report found")
        print("  Run: python scripts/setup_mutation_testing.py --run")
        return
    
    print("\n[RESULTS]")
    with open(report_path) as f:
        content = f.read()
        print(content[:1500])  # First 1500 chars
        if len(content) > 1500:
            print("\n... (truncated)")
    
    print("\n[INTERPRETATION]")
    print("  - Killed mutants: Tests caught the bug -> GOOD")
    print("  - Survived mutants: Tests didn't catch the bug -> NEEDS IMPROVEMENT")
    print("  - Mutation Score = killed / total")
    print("  - Target: >60% for critical modules")


def main():
    parser = argparse.ArgumentParser(
        description='Mutation Testing Setup - Step 3 of 4'
    )
    parser.add_argument('--check', action='store_true',
                        help='Check available mutation testing tools')
    parser.add_argument('--install', action='store_true',
                        help='Install mutatest (Windows-compatible)')
    parser.add_argument('--run', action='store_true',
                        help='Run mutation testing')
    parser.add_argument('--target', default='auth_service.py',
                        help='Target file to mutate (default: auth_service.py)')
    parser.add_argument('--summary', action='store_true',
                        help='Show mutation testing summary')
    
    args = parser.parse_args()
    
    print("=" * 60)
    print("MUTATION TESTING SETUP - Step 3 of 4")
    print("=" * 60)
    print("\nGoal: Measure test effectiveness (do tests catch bugs?)")
    print("Tool: mutatest (Windows-compatible)")
    print("Alternative: mutmut (requires WSL)")
    print()
    
    if args.check:
        available = check_tool_availability()
        sys.exit(0 if available else 1)
    
    elif args.install:
        if install_mutatest():
            print("\n[SUCCESS] Step 3 setup complete")
            print("\nNext: Run with --run to test effectiveness")
        else:
            print("\n[FAILED] Could not install mutatest")
            sys.exit(1)
    
    elif args.run:
        # First check if mutatest is available
        try:
            subprocess.run(
                [sys.executable, "-m", "mutatest", "--version"],
                capture_output=True,
                timeout=5
            )
        except:
            print("[ERROR] mutatest not found. Run with --install first.")
            sys.exit(1)
        
        success = run_mutatest(args.target)
        if success:
            create_summary()
            print("\n[DONE] Step 3 COMPLETE: Mutation testing executed")
            print(f"\nReport saved: mutation_report.yaml")
            print("\nNext: Run Step 4 - Continuous Truth Engine")
        else:
            print("\n[WARNING] Mutation testing incomplete")
            sys.exit(1)
    
    elif args.summary:
        create_summary()
    
    else:
        parser.print_help()
        print("\n[HINT] Recommended sequence:")
        print("  1. python scripts/setup_mutation_testing.py --check")
        print("  2. python scripts/setup_mutation_testing.py --install")
        print("  3. python scripts/setup_mutation_testing.py --run --target=auth_service.py")


if __name__ == '__main__':
    main()
