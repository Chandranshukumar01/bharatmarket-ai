import pytest
import statistics
from datetime import datetime, timedelta
from backend.quality_control.validation.anomaly_detector import AnomalyDetector, AnomalyReport, MultiMetricAnomalyDetector

@pytest.fixture
def detector():
    return AnomalyDetector(metric_name="test_metric", window_size=10, min_samples=5)

@pytest.mark.unit
def test_anomaly_report_to_dict():
    report = AnomalyReport(
        metric_name="test",
        anomaly_type="spike",
        severity="high",
        current_value=100.0,
        expected_range=(0, 50),
        deviation=5.0,
        timestamp=datetime(2026, 1, 1)
    )
    d = report.to_dict()
    assert d["metric_name"] == "test"
    assert d["severity"] == "high"
    assert d["current_value"] == 100.0
    assert d["timestamp"] == "2026-01-01T00:00:00"

@pytest.mark.unit
def test_add_observation_updates_baseline(detector):
    # Add 4 observations (min_samples = 5)
    for i in range(4):
        detector.add_observation(10.0)
    assert detector.baseline_mean == 0.0
    
    # Add 5th observation
    detector.add_observation(10.0)
    assert detector.baseline_mean == 10.0
    assert detector.baseline_std == 0.0

@pytest.mark.unit
def test_detect_anomaly_zscore_spike(detector):
    # Feed baseline data
    for _ in range(5):
        detector.add_observation(10.0)
    
    # Update baseline explicitly to make sure std is not 0 for z-score calculation if needed
    # Wait, stdev([10, 10, 10, 10, 10]) is 0.
    # Let's add some variance to avoid zero division in older versions or tests
    detector.reset()
    for v in [9, 11, 10, 9, 11]:
        detector.add_observation(v)
    
    # mean=10, std ~ 1.0 (approx)
    
    # Test a huge spike
    report = detector.detect_anomaly(50.0)
    assert report is not None
    assert report.severity == "critical"
    assert report.anomaly_type == "spike"

@pytest.mark.unit
def test_detect_anomaly_zscore_none_if_normal(detector):
    for v in [9, 11, 10, 9, 11]:
        detector.add_observation(v)
    
    report = detector.detect_anomaly(10.5)
    assert report is None

@pytest.mark.unit
def test_classify_anomaly_type(detector):
    detector.baseline_mean = 100.0
    assert detector._classify_anomaly_type(250.0) == "spike"
    assert detector._classify_anomaly_type(30.0) == "drop"
    assert detector._classify_anomaly_type(120.0) == "elevated"
    assert detector._classify_anomaly_type(80.0) == "reduced"

@pytest.mark.unit
def test_detect_iqr_anomaly(detector):
    detector.reset()
    # 10 samples to have clean quartiles
    data = [10, 11, 12, 10, 11, 12, 10, 11, 12, 11]
    for v in data:
        detector.add_observation(v)
    
    # IQR = Q3 - Q1. Q1 ~ 10, Q3 ~ 12. IQR ~ 2.
    # Upper bound = 12 + 1.5*2 = 15.
    
    # Normal value
    assert detector.detect_iqr_anomaly(13.0) is None
    
    # Outlier
    report = detector.detect_iqr_anomaly(25.0)
    assert report is not None
    assert report.anomaly_type == "iqr_outlier"
    assert report.severity in ["critical", "high"]

@pytest.mark.unit
def test_detect_pattern_change(detector):
    detector.reset()
    detector.min_samples = 3
    # Need min_samples * 2 = 6 samples
    # Older segment: [10, 10, 10]
    # Newer segment: [50, 50, 50]
    for v in [10, 10, 10, 50, 50, 50]:
        detector.add_observation(v)
        
    report = detector.detect_pattern_change()
    assert report is not None
    assert report.anomaly_type == "pattern_shift"
    assert report.severity == "high"

@pytest.mark.unit
def test_is_in_anomaly_period(detector):
    # No history
    assert detector.is_in_anomaly_period() is False
    
    # Add a mock critical anomaly
    report = AnomalyReport(
        metric_name="test",
        anomaly_type="spike",
        severity="critical",
        current_value=100.0,
        expected_range=(0, 50),
        deviation=10.0,
        timestamp=datetime.now()
    )
    detector.anomaly_history.append(report)
    assert detector.is_in_anomaly_period() is True
    
    # Old anomaly
    report.timestamp = datetime.now() - timedelta(minutes=10)
    assert detector.is_in_anomaly_period(window_minutes=5) is False

@pytest.mark.unit
def test_get_anomaly_summary(detector):
    for i in range(5):
        detector.add_observation(10.0)
    summary = detector.get_anomaly_summary()
    assert summary["metric_name"] == "test_metric"
    assert summary["total_anomalies"] == 0

@pytest.mark.unit
def test_multi_metric_anomaly_detector():
    multi = MultiMetricAnomalyDetector()
    # Need at least 2 samples to have std > 0
    d1 = AnomalyDetector("m1", min_samples=2)
    d2 = AnomalyDetector("m2", min_samples=2)
    
    multi.add_detector("m1", d1)
    multi.add_detector("m2", d2)
    
    multi.add_correlation_rule(metrics=["m1", "m2"], threshold=0.5, severity="critical")
    
    # No anomalies yet
    assert len(multi.check_correlations()) == 0
    
    # Trigger anomalies in both
    # D1
    d1.add_observation(10)
    d1.add_observation(11) # std ~ 0.7
    d1.detect_anomaly(100) # z-score ~ 120 -> critical
    
    # D2
    d2.add_observation(10)
    d2.add_observation(11)
    d2.detect_anomaly(100)
    
    alerts = multi.check_correlations()
    assert len(alerts) == 1
    assert alerts[0]["type"] == "correlated_anomaly"

@pytest.mark.unit
def test_boundary_branches(detector):
    # Coverage for lines 111, 193, 243 (early returns for insufficient data)
    detector.reset()
    detector.min_samples = 10
    
    detector._update_baseline() # line 111
    assert detector.detect_iqr_anomaly(10) is None # line 193
    assert detector.detect_pattern_change() is None # line 243
    
    # Coverage for line 125, 128 (z-score zero std)
    detector.reset()
    detector.min_samples = 2
    detector.add_observation(10)
    assert detector.detect_anomaly(10) is None # line 125 (len < min_samples)
    detector.add_observation(10)
    # std is now 0
    assert detector.detect_anomaly(10) is None # line 128 path

@pytest.mark.unit
def test_severity_levels(detector):
    detector.reset()
    for v in [9, 11, 10, 9, 11]:
        detector.add_observation(v)
    # mean=10, std ~ 0.89
    
    # 2 < z < 3 -> medium (line 138-139)
    report = detector.detect_anomaly(12.5) # z ~ 2.8
    assert report.severity == "medium"
    
    # 3 < z < 5 -> high (line 136-137)
    report = detector.detect_anomaly(14.0) # z ~ 4.4
    assert report.severity == "high"

@pytest.mark.unit
def test_iqr_severity_and_lower_bound(detector):
    detector.reset()
    for v in [10, 11, 12, 10, 11, 12, 10, 11]:
        detector.add_observation(v)
    # q1=10, q3=12, iqr=2. Upper=15, Lower=7.
    
    # Lower bound outlier
    report = detector.detect_iqr_anomaly(5.0) # dist=2, dev=1.0 -> medium
    assert report.severity == "medium"
    
    # Critical severity IQR
    report = detector.detect_iqr_anomaly(25.0) # dist=10, dev=5 -> critical
    assert report.severity == "critical"

@pytest.mark.unit
def test_pattern_change_zero_division(detector):
    detector.reset()
    detector.min_samples = 1
    # Test zero older_avg case (line 253)
    for v in [0, 0, 10, 10]:
        detector.add_observation(v)
    report = detector.detect_pattern_change()
    # It returns None because change_ratio is forced to 0.0 when older_avg is 0
    assert report is None
    
    # Test significant shift case (line 258+)
    detector.reset()
    for v in [10, 10, 20, 20]:
        detector.add_observation(v)
    report = detector.detect_pattern_change()
    assert report is not None
    assert report.severity == "high" # ratio = 10/10 = 1.0 > 0.5

@pytest.mark.unit
def test_multi_metric_missing_detector():
    multi = MultiMetricAnomalyDetector()
    multi.add_correlation_rule(metrics=["missing"], threshold=0.5, severity="high")
    assert len(multi.check_correlations()) == 0 # line 363-364
