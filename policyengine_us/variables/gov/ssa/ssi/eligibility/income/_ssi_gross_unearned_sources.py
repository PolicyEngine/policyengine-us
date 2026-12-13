from policyengine_us.model_api import *


def ssi_gross_unearned_sources(parameters: ParameterNode, period: Period) -> list:
    """
    Returns SSI's unearned income sources together with the sources SSI
    excludes: interest and dividends since July 2004 (42 U.S.C. 1382a(b)(23),
    20 CFR 416.1124(c)(22)).

    Programs whose own rule counts those sources, or takes them off in its
    own step, sum this list by source.
    """
    p = parameters(period).gov.ssa.ssi.income
    sources = list(p.sources.unearned)
    excluded = [s for s in p.exclusions.unearned_sources if s not in sources]
    return sources + excluded
