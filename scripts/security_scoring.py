"""Security scoring and risk assessment."""

from typing import Dict, List, Any
from dataclasses import dataclass
from enum import Enum
import json
import logging

logger = logging.getLogger(__name__)


class RiskLevel(Enum):
    CRITICAL = 4
    HIGH = 3
    MEDIUM = 2
    LOW = 1
    INFO = 0


@dataclass
class SecurityScore:
    overall: int
    category_scores: Dict[str, int]
    max_score: int = 100
    
    @property
    def percentage(self) -> float:
        return (self.overall / self.max_score) * 100


class SecurityScorer:
    """Calculate security score based on various factors."""
    
    CATEGORIES = {
        "authentication": 20,
        "authorization": 15,
        "data_protection": 20,
        "input_validation": 15,
        "infrastructure": 15,
        "logging_monitoring": 15
    }
    
    def __init__(self):
        self.findings: List[Dict] = []
    
    def add_finding(self, category: str, severity: RiskLevel, description: str):
        """Add a security finding."""
        self.findings.append({
            "category": category,
            "severity": severity,
            "description": description,
            "score_impact": self._calculate_impact(severity)
        })
    
    def _calculate_impact(self, severity: RiskLevel) -> int:
        """Calculate score impact based on severity."""
        impacts = {
            RiskLevel.CRITICAL: -20,
            RiskLevel.HIGH: -10,
            RiskLevel.MEDIUM: -5,
            RiskLevel.LOW: -2,
            RiskLevel.INFO: -1
        }
        return impacts.get(severity, -1)
    
    def calculate_score(self) -> SecurityScore:
        """Calculate overall security score."""
        category_scores = {cat: max_score for cat, max_score in self.CATEGORIES.items()}
        
        for finding in self.findings:
            cat = finding["category"]
            impact = finding["score_impact"]
            
            if cat in category_scores:
                category_scores[cat] = max(0, category_scores[cat] + impact)
        
        overall = sum(category_scores.values())
        
        return SecurityScore(
            overall=overall,
            category_scores=category_scores,
            max_score=sum(self.CATEGORIES.values())
        )
    
    def generate_report(self) -> Dict[str, Any]:
        """Generate comprehensive security score report."""
        score = self.calculate_score()
        
        critical_count = len([f for f in self.findings if f["severity"] == RiskLevel.CRITICAL])
        high_count = len([f for f in self.findings if f["severity"] == RiskLevel.HIGH])
        
        return {
            "score": {
                "overall": score.overall,
                "percentage": round(score.percentage, 1),
                "max": score.max_score,
                "grade": self._get_grade(score.percentage)
            },
            "category_breakdown": score.category_scores,
            "findings_summary": {
                "total": len(self.findings),
                "critical": critical_count,
                "high": high_count,
                "medium": len([f for f in self.findings if f["severity"] == RiskLevel.MEDIUM]),
                "low": len([f for f in self.findings if f["severity"] == RiskLevel.LOW])
            },
            "top_issues": self._get_top_issues(5),
            "recommendations": self._generate_recommendations()
        }
    
    def _get_grade(self, percentage: float) -> str:
        """Convert percentage to letter grade."""
        if percentage >= 90:
            return "A"
        elif percentage >= 80:
            return "B"
        elif percentage >= 70:
            return "C"
        elif percentage >= 60:
            return "D"
        else:
            return "F"
    
    def _get_top_issues(self, count: int) -> List[Dict]:
        """Get top issues by severity."""
        sorted_findings = sorted(
            self.findings,
            key=lambda x: x["severity"].value,
            reverse=True
        )
        return sorted_findings[:count]
    
    def _generate_recommendations(self) -> List[str]:
        """Generate recommendations based on findings."""
        recs = []
        
        critical_count = len([f for f in self.findings if f["severity"] == RiskLevel.CRITICAL])
        if critical_count > 0:
            recs.append(f"Address {critical_count} critical security issues immediately")
        
        if any(f["category"] == "authentication" for f in self.findings):
            recs.append("Review and strengthen authentication mechanisms")
        
        if any(f["category"] == "data_protection" for f in self.findings):
            recs.append("Implement encryption for sensitive data at rest and in transit")
        
        if any(f["category"] == "input_validation" for f in self.findings):
            recs.append("Add comprehensive input validation and sanitization")
        
        return recs


def run_security_scoring() -> Dict:
    """Run security scoring assessment."""
    scorer = SecurityScorer()
    
    # Add findings based on known issues
    # This would normally come from actual security scans
    
    return scorer.generate_report()
