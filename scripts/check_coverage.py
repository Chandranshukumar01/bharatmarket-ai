"""Coverage gate script - Week 3 Day 1 Implementation.

Validates that test coverage meets minimum threshold.
Fails CI if coverage is below target.

Usage:
    python scripts/check_coverage.py --min-coverage=85 --xml-file=coverage.xml
"""

import argparse
import sys
import xml.etree.ElementTree as ET
from pathlib import Path


def parse_coverage_xml(xml_path: str) -> float:
    """Parse coverage.xml and extract line coverage percentage."""
    tree = ET.parse(xml_path)
    root = tree.getroot()
    
    # Extract line-rate (0.0 to 1.0)
    line_rate = root.get("line-rate")
    if line_rate is None:
        # Try packages/package/classes format
        packages = root.find("packages")
        if packages is not None:
            total_lines = 0
            covered_lines = 0
            for package in packages.findall("package"):
                for classes in package.findall("classes"):
                    for cls in classes.findall("class"):
                        for lines in cls.findall("lines"):
                            for line in lines.findall("line"):
                                total_lines += 1
                                hits = int(line.get("hits", 0))
                                if hits > 0:
                                    covered_lines += 1
            
            if total_lines > 0:
                return covered_lines / total_lines
        
        raise ValueError(f"Could not find coverage data in {xml_path}")
    
    return float(line_rate)


def check_coverage(xml_path: str, min_coverage: float) -> dict:
    """Check if coverage meets minimum threshold."""
    try:
        actual_coverage = parse_coverage_xml(xml_path)
        actual_percent = actual_coverage * 100
        
        passed = actual_percent >= min_coverage
        
        return {
            "passed": passed,
            "actual": actual_percent,
            "required": min_coverage,
            "message": (
                f"✅ Coverage {actual_percent:.1f}% meets minimum {min_coverage}%"
                if passed
                else f"❌ Coverage {actual_percent:.1f}% below minimum {min_coverage}%"
            ),
        }
        
    except FileNotFoundError:
        return {
            "passed": False,
            "actual": 0.0,
            "required": min_coverage,
            "message": f"❌ Coverage file not found: {xml_path}",
        }
        
    except Exception as e:
        return {
            "passed": False,
            "actual": 0.0,
            "required": min_coverage,
            "message": f"❌ Error parsing coverage: {e}",
        }


def main():
    parser = argparse.ArgumentParser(description="Check test coverage threshold")
    parser.add_argument(
        "--min-coverage",
        type=float,
        default=85.0,
        help="Minimum required coverage percentage (default: 85)",
    )
    parser.add_argument(
        "--xml-file",
        type=str,
        default="coverage.xml",
        help="Path to coverage XML file (default: coverage.xml)",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Print detailed output",
    )
    
    args = parser.parse_args()
    
    result = check_coverage(args.xml_file, args.min_coverage)
    
    if args.verbose:
        print(f"\n{'='*60}")
        print(f"COVERAGE GATE CHECK")
        print(f"{'='*60}")
        print(f"Required: {result['required']:.1f}%")
        print(f"Actual:   {result['actual']:.1f}%")
        print(f"Status:   {result['message']}")
        print(f"{'='*60}\n")
    else:
        print(result["message"])
    
    # Exit with appropriate code
    sys.exit(0 if result["passed"] else 1)


if __name__ == "__main__":
    main()
