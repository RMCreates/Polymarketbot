def test_settings_defaults():
    from config.settings import Settings
    s = Settings()
    assert s.live_trading is False
    assert s.min_edge_threshold == 0.03
    assert s.max_single_position_usd == 10.0
    assert s.max_favorable_position_usd == 20.0
    assert s.favorable_edge_threshold == 0.08
    assert s.max_total_exposure_usd == 100.0
    assert s.signal_provider == "null_signal"

def test_live_trading_defaults_false():
    from config.settings import Settings
    s = Settings()
    assert s.live_trading is False

def test_tiered_sizing_thresholds():
    from config.settings import Settings
    s = Settings()
    assert s.favorable_edge_threshold == 0.08
    assert s.favorable_confidence_threshold == 0.70
