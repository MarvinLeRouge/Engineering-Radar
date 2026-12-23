import pytest
from radar_core.badge import BadgeResponse, badge_color, score_out_of_100


@pytest.mark.parametrize(
    ("score", "color"),
    [
        (10.0, "brightgreen"),
        (8.0, "brightgreen"),
        (7.9, "green"),
        (6.0, "green"),
        (4.0, "yellow"),
        (2.0, "orange"),
        (1.9, "red"),
        (0.0, "red"),
    ],
)
def test_badge_color_follows_the_score_bands(score, color):
    assert badge_color(score) == color


def test_badge_serializes_to_the_shields_io_endpoint_shape():
    badge = BadgeResponse(label="quality", message="74/100", color="green")

    assert badge.model_dump(by_alias=True) == {
        "schemaVersion": 1,
        "label": "quality",
        "message": "74/100",
        "color": "green",
        "cacheSeconds": 600,
    }


@pytest.mark.parametrize(
    ("score", "message"),
    [(8.9, "89/100"), (8.45, "85/100"), (7.44, "74/100"), (10.0, "100/100"), (0.0, "0/100")],
)
def test_score_out_of_100_is_shown_out_of_100_rounded_half_up(score, message):
    # Half up, like the dashboard's Math.round, so the badge and the report agree.
    assert score_out_of_100(score) == message
