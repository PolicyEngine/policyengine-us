"""Ohio's lower Medicaid limit for insured children starts on January 1, 2014.

Ohio's Medicaid plan (OH-13-0025, pages S30 and S54) sets the limit from that
date. The first year the model computes is 2015, so no household test can tell a
2014 start from a 2015 one, and a YAML test cannot read a parameter. This reads
the built system, which backdates a parameter only when its first value is dated
after the start of 2015. These parameters have a value from year 0, so
backdating leaves their 2014 change in place.
"""

import pytest

from policyengine_us.system import system


@pytest.mark.parametrize("category", ["infant", "young_child", "older_child"])
def test_oh_limit_with_other_coverage_starts_in_january_2014(category):
    categories = system.parameters.gov.hhs.medicaid.eligibility.categories
    limit = getattr(categories, category).income_limit_with_other_coverage.OH
    # .inf means no separate limit; 1.61 is 156% plus the 5-point disregard.
    assert limit("2013-12-31") == float("inf")
    assert limit("2014-01-01") == 1.61
