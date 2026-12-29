import sys
import pytest
import app as dashboard
from unittest.mock import MagicMock, patch, PropertyMock
from PyQt5.QtWidgets import QApplication

# Ensure a QApplication exists before importing widgets
app = QApplication.instance() or QApplication(sys.argv)

from app import (
    format_timestamp,
    Measure,
    Moisture,
    DayForecast,
    DashboardWidget,
    DashboardLevelWidget,
    DashboardWeatherWidget,
    MainWindow,
    CONFIG,
)


# ---------------------------------------------------------------------------
# 1. format_timestamp — pure function
# ---------------------------------------------------------------------------

class TestFormatTimestamp:
    def test_utc_z_suffix_winter(self):
        # 2024-01-15 12:30:00 UTC → CET (UTC+1) = 13:30:00
        result = format_timestamp("2024-01-15T12:30:00Z")
        assert result == "13:30:00 15/01/2024"

    def test_utc_offset_suffix_winter(self):
        result = format_timestamp("2024-01-15T12:30:00+00:00")
        assert result == "13:30:00 15/01/2024"

    def test_summer_dst(self):
        # 2024-07-15 12:00:00 UTC → CEST (UTC+2) = 14:00:00
        result = format_timestamp("2024-07-15T12:00:00Z")
        assert result == "14:00:00 15/07/2024"

    def test_winter_no_dst(self):
        # 2024-12-01 08:00:00 UTC → CET (UTC+1) = 09:00:00
        result = format_timestamp("2024-12-01T08:00:00Z")
        assert result == "09:00:00 01/12/2024"

    def test_invalid_string(self):
        assert format_timestamp("not-a-date") == "Invalid timestamp"

    def test_empty_string(self):
        assert format_timestamp("") == "Invalid timestamp"

    def test_none_input(self):
        assert format_timestamp(None) == "Invalid timestamp"


# ---------------------------------------------------------------------------
# 2. Dataclasses
# ---------------------------------------------------------------------------

class TestMeasure:
    def test_defaults(self):
        m = Measure()
        assert m.temperature == 0
        assert m.humidity == 0
        assert m.timestamp == ""

    def test_custom_values(self):
        m = Measure(temperature=22.5, humidity=55.0, timestamp="2024-01-01T00:00:00Z")
        assert m.temperature == 22.5
        assert m.humidity == 55.0
        assert m.timestamp == "2024-01-01T00:00:00Z"


class TestMoisture:
    def test_defaults(self):
        m = Moisture()
        assert m.value == 0
        assert m.timestamp == ""

    def test_custom_values(self):
        m = Moisture(value=7.5, timestamp="2024-06-01T10:00:00Z")
        assert m.value == 7.5
        assert m.timestamp == "2024-06-01T10:00:00Z"


# ---------------------------------------------------------------------------
# 3. DashboardWidget.humidityColor
# ---------------------------------------------------------------------------

class TestHumidityColor:
    @pytest.fixture(autouse=True)
    def widget(self):
        self.w = DashboardWidget("TEST")

    def test_below_40(self):
        assert self.w.humidityColor(39) == "red"

    def test_at_40(self):
        assert self.w.humidityColor(40) == "black"

    def test_mid_range(self):
        assert self.w.humidityColor(50) == "black"

    def test_at_60(self):
        assert self.w.humidityColor(60) == "black"

    def test_above_60(self):
        assert self.w.humidityColor(61) == "red"

    def test_zero(self):
        assert self.w.humidityColor(0) == "red"

    def test_100(self):
        assert self.w.humidityColor(100) == "red"


# ---------------------------------------------------------------------------
# 4. DashboardLevelWidget.getLevelIcon — index logic
# ---------------------------------------------------------------------------

class TestGetLevelIcon:
    @pytest.fixture(autouse=True)
    def widget(self):
        self.w = DashboardLevelWidget("TEST", "images/oleandr.png")

    def test_level_0(self):
        assert self.w.getLevelIcon(0) is self.w.levelIcons[0]

    def test_level_2(self):
        assert self.w.getLevelIcon(2) is self.w.levelIcons[0]

    def test_level_3(self):
        assert self.w.getLevelIcon(3) is self.w.levelIcons[1]

    def test_level_5(self):
        assert self.w.getLevelIcon(5) is self.w.levelIcons[1]

    def test_level_6(self):
        assert self.w.getLevelIcon(6) is self.w.levelIcons[2]

    def test_level_8(self):
        assert self.w.getLevelIcon(8) is self.w.levelIcons[2]

    def test_level_9(self):
        assert self.w.getLevelIcon(9) is self.w.levelIcons[3]

    def test_level_11(self):
        assert self.w.getLevelIcon(11) is self.w.levelIcons[3]

    def test_level_12(self):
        assert self.w.getLevelIcon(12) is self.w.levelIcons[4]

    def test_level_15(self):
        assert self.w.getLevelIcon(15) is self.w.levelIcons[4]


# ---------------------------------------------------------------------------
# 5. DashboardWidget.updateValues — label updates
# ---------------------------------------------------------------------------

class TestDashboardWidgetUpdateValues:
    @pytest.fixture(autouse=True)
    def widget(self):
        self.w = DashboardWidget("TEST")

    def test_labels_update(self):
        self.w.updateValues(23.4, 55, "2024-01-15T12:00:00Z")
        assert self.w.labelTemperature.text() == "23.4"
        assert self.w.labelHumidity.text() == "55.0"
        assert "13:00:00 15/01/2024" in self.w.timestampLabel.text()


# ---------------------------------------------------------------------------
# 6. MainWindow — InfluxDB methods with mocked client
# ---------------------------------------------------------------------------

@pytest.fixture
def main_window():
    """Create a MainWindow with a mocked InfluxDB client (skip real connection)."""
    with patch("app.InfluxDBClient") as MockClient:
        mock_client = MagicMock()
        MockClient.return_value = mock_client
        # Default query returns empty result so __init__'s fetchData/applyTheme don't crash
        mock_client.query.return_value = MagicMock(
            raw={"series": [{"values": [["2024-01-01T00:00:00Z", 100]]}]}
        )
        window = MainWindow()
        yield window, mock_client


class TestGetIllumination:
    def test_returns_value(self, main_window):
        window, mock_client = main_window
        mock_client.query.return_value = MagicMock(
            raw={"series": [{"values": [[None, 42]]}]}
        )
        assert window.getIllumination() == 42

    def test_exception_returns_100(self, main_window):
        window, mock_client = main_window
        mock_client.query.side_effect = Exception("connection error")
        assert window.getIllumination() == 100


class TestGetMeasure:
    def test_returns_measure(self, main_window):
        window, mock_client = main_window
        mock_client.query.return_value = MagicMock(
            raw={
                "series": [
                    {"values": [["2024-01-15T12:00:00Z", 55.0, 22.5]]}
                ]
            }
        )
        m = window.getMeasure("workRoomTempSensor")
        assert isinstance(m, Measure)
        assert m.temperature == 22.5
        assert m.humidity == 55.0
        assert m.timestamp == "2024-01-15T12:00:00Z"

    def test_exception_returns_none(self, main_window):
        window, mock_client = main_window
        mock_client.query.side_effect = Exception("query failed")
        assert window.getMeasure("workRoomTempSensor") is None


class TestGetMoisture:
    def test_returns_moisture(self, main_window):
        window, mock_client = main_window
        mock_client.query.return_value = MagicMock(
            raw={"series": [{"values": [["2024-06-01T10:00:00Z", 7.5]]}]}
        )
        m = window.getMoisture("flowerOleandrSensor")
        assert isinstance(m, Moisture)
        assert m.value == 7.5
        assert m.timestamp == "2024-06-01T10:00:00Z"

    def test_exception_returns_none(self, main_window):
        window, mock_client = main_window
        mock_client.query.side_effect = Exception("query failed")
        assert window.getMoisture("flowerOleandrSensor") is None


class TestFetchData:
    def test_widgets_updated_on_success(self, main_window):
        window, mock_client = main_window

        measure = Measure(temperature=21.0, humidity=50.0, timestamp="2024-01-15T12:00:00Z")
        moisture = Moisture(value=8.0, timestamp="2024-01-15T12:00:00Z")

        with patch.object(window, "getMeasure", return_value=measure), \
             patch.object(window, "getMoisture", return_value=moisture), \
             patch.object(window, "getWeather", return_value=None):
            window.fetchData()

        assert window.widgets["workRoom"].labelTemperature.text() == "21.0"
        assert window.widgets["workRoom"].labelHumidity.text() == "50.0"
        assert window.widgets["outdoor"].labelTemperature.text() == "21.0"
        assert window.widgets["outdoor"].labelHumidity.text() == "50.0"


    def test_widgets_not_updated_on_none(self, main_window):
        window, mock_client = main_window

        # Store original text
        orig_temp = window.widgets["workRoom"].labelTemperature.text()

        with patch.object(window, "getMeasure", return_value=None), \
             patch.object(window, "getMoisture", return_value=None):
            window.fetchData()

        # Labels should remain unchanged
        assert window.widgets["workRoom"].labelTemperature.text() == orig_temp


class TestApplyTheme:
    def test_dark_theme_below_threshold(self, main_window):
        window, mock_client = main_window

        with patch.object(window, "getIllumination", return_value=10), \
             patch.object(window, "setDarkTheme") as mock_dark, \
             patch.object(window, "setLightTheme") as mock_light:
            window.applyTheme()
            mock_dark.assert_called_once()
            mock_light.assert_not_called()

    def test_light_theme_at_threshold(self, main_window):
        window, mock_client = main_window

        with patch.object(window, "getIllumination", return_value=CONFIG["ILLUMINATION_THRESHOLD"]), \
             patch.object(window, "setDarkTheme") as mock_dark, \
             patch.object(window, "setLightTheme") as mock_light:
            window.applyTheme()
            mock_light.assert_called_once()
            mock_dark.assert_not_called()

    def test_light_theme_above_threshold(self, main_window):
        window, mock_client = main_window

        with patch.object(window, "getIllumination", return_value=50), \
             patch.object(window, "setDarkTheme") as mock_dark, \
             patch.object(window, "setLightTheme") as mock_light:
            window.applyTheme()
            mock_light.assert_called_once()
            mock_dark.assert_not_called()


# ---------------------------------------------------------------------------
# DayForecast dataclass
# ---------------------------------------------------------------------------

class TestDayForecast:
    def test_defaults(self):
        f = DayForecast()
        assert f.date == ""
        assert f.temp_max == 0
        assert f.temp_min == 0
        assert f.weathercode == 0

    def test_custom_values(self):
        f = DayForecast(date="2024-03-01", temp_max=15.0, temp_min=3.0, weathercode=61)
        assert f.date == "2024-03-01"
        assert f.temp_max == 15.0
        assert f.temp_min == 3.0
        assert f.weathercode == 61


# ---------------------------------------------------------------------------
# DashboardWeatherWidget
# ---------------------------------------------------------------------------

class TestDashboardWeatherWidget:
    @pytest.fixture(autouse=True)
    def widget(self):
        self.w = DashboardWeatherWidget()

    def test_update_values(self):
        forecasts = [
            DayForecast(date="2024-03-04", temp_max=12.0, temp_min=3.0, weathercode=0),
            DayForecast(date="2024-03-05", temp_max=10.0, temp_min=1.0, weathercode=61),
            DayForecast(date="2024-03-06", temp_max=8.0, temp_min=-2.0, weathercode=71),
            DayForecast(date="2024-03-07", temp_max=14.0, temp_min=5.0, weathercode=3),
            DayForecast(date="2024-03-08", temp_max=16.0, temp_min=7.0, weathercode=95),
        ]
        self.w.updateValues(forecasts)

        assert self.w.dayLabels[0].text() == "Mo"
        assert self.w.dayLabels[1].text() == "Di"
        assert self.w.dayLabels[2].text() == "Mi"
        assert self.w.dayLabels[3].text() == "Do"
        assert self.w.dayLabels[4].text() == "Fr"

        assert self.w.tempLabels[0].text() == "3° / 12°"
        assert self.w.tempLabels[1].text() == "1° / 10°"
        assert self.w.tempLabels[2].text() == "-2° / 8°"

        assert self.w.condLabels[0].text() == "Klar"
        assert self.w.condLabels[1].text() == "Regen"
        assert self.w.condLabels[2].text() == "Schnee"
        assert self.w.condLabels[3].text() == "Bewölkt"
        assert self.w.condLabels[4].text() == "Gewitter"

        assert "Last updated:" in self.w.timestampLabel.text()


# ---------------------------------------------------------------------------
# MainWindow.getWeather
# ---------------------------------------------------------------------------

class TestGetWeather:
    def test_success(self, main_window):
        window, _ = main_window
        mock_response = MagicMock()
        mock_response.json.return_value = {
            "daily": {
                "time": ["2024-03-04", "2024-03-05"],
                "temperature_2m_max": [12.0, 10.0],
                "temperature_2m_min": [3.0, 1.0],
                "weathercode": [0, 61],
            }
        }
        mock_response.raise_for_status = MagicMock()

        with patch("app.requests.get", return_value=mock_response):
            result = window.getWeather()

        assert len(result) == 2
        assert result[0].date == "2024-03-04"
        assert result[0].temp_max == 12.0
        assert result[0].temp_min == 3.0
        assert result[0].weathercode == 0
        assert result[1].weathercode == 61

    def test_failure_returns_none(self, main_window):
        window, _ = main_window

        with patch("app.requests.get", side_effect=Exception("network error")):
            result = window.getWeather()

        assert result is None


# ---------------------------------------------------------------------------
# Local config file
# ---------------------------------------------------------------------------

class TestLocalConfig:
    def test_overrides_only_known_influxdb_keys(self, tmp_path):
        path = tmp_path / "config.json"
        path.write_text('{"INFLUXDB_HOST": "db.example", "INFLUXDB_SSL": true, "INFLUXDB_X": 1, "OPEN_METEO_URL": "x"}')
        with patch.dict(dashboard.CONFIG):
            dashboard.load_local_config(path)
            assert dashboard.CONFIG["INFLUXDB_HOST"] == "db.example"
            assert dashboard.CONFIG["INFLUXDB_SSL"] is True
            assert "INFLUXDB_X" not in dashboard.CONFIG
            assert dashboard.CONFIG["OPEN_METEO_URL"] != "x"

    @pytest.mark.parametrize("content", [None, "not json", "[]"])
    def test_missing_or_broken_file_keeps_defaults(self, tmp_path, content):
        path = tmp_path / "config.json"
        if content is not None:
            path.write_text(content)
        before = dict(dashboard.CONFIG)
        dashboard.load_local_config(path)
        assert dashboard.CONFIG == before
