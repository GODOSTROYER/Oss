"""Candidate regression tests for option A."""
from datetime import timedelta
from unittest import mock

import dagster as dg
import pytest
from dagster._core.definitions import freshness
from dagster._core.definitions.freshness import FreshnessPolicy
from dagster_shared.check import CheckError


def test_deserialization_does_not_sample_cron_ticks():
    policy = FreshnessPolicy.cron(deadline_cron="0 6,12 * * *", lower_bound_delta=timedelta(hours=1))
    ser = dg.serialize_value(policy)
    with mock.patch.object(freshness, "get_smallest_cron_interval", side_effect=AssertionError):
        assert dg.deserialize_value(ser) == policy


def test_user_construction_still_validates():
    with pytest.raises(CheckError, match="smallest cron interval"):
        FreshnessPolicy.cron(deadline_cron="0 6,12 * * *", lower_bound_delta=timedelta(hours=7))


def test_deserialization_keeps_cheap_checks():
    ser = dg.serialize_value(
        FreshnessPolicy.cron(deadline_cron="0 6 * * *", lower_bound_delta=timedelta(hours=1))
    )
    with pytest.raises(Exception, match="Invalid cron string"):
        dg.deserialize_value(ser.replace("0 6 * * *", "nope"))
    with pytest.raises(Exception, match="Invalid IANA timezone"):
        dg.deserialize_value(ser.replace("UTC", "Not/AZone"))
