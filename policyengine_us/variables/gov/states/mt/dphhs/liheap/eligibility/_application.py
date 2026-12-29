"""Monthly evidence for Montana LIHEAP manual section 3.11."""

from policyengine_us.model_api import MONTHS_IN_YEAR, clip, np
from policyengine_us.tools.general import has_input_for_period


def application_months(spm_unit, period):
    """Yield the households applying in each month and their application period."""
    months = clip(spm_unit("mt_liheap_application_month", period), 1, MONTHS_IN_YEAR)
    for month in np.unique(months):
        yield months == month, period.first_month.offset(int(month) - 1)


def heating_season(application):
    """Parameter year for the heating season that starts in October (ARM 37.70.401)."""
    return application.this_year.offset(int(application.start.month >= 10))


def has_year_demographics(simulation, year):
    """Whether a simulation has state-level inputs for ``year``."""
    return any(
        has_input_for_period(simulation, variable, year)
        for variable in ("state_code", "state_code_str", "state_fips", "state_name")
    )


def prior_reference_periods(simulation, application):
    """Return (prior_month, unit_month, unit_year) for a LIHEAP application month.

    Section 3.11 checks the month before application. For January applications
    in single-year simulations (where the prior calendar year has no state or
    demographic inputs), keep ``prior_month`` for explicit prior-December
    SSI/TANF inputs while reading state-scoped TANF rules and annual
    demographics from ``application`` and its year.
    """
    prior = application.offset(-1)
    if prior.this_year == application.this_year or has_year_demographics(
        simulation, prior.this_year
    ):
        return prior, prior, prior.this_year
    return prior, application, application.this_year


def receives_tanf(spm_unit, application, parameters):
    # The national TANF total is annual. Apply its take-up and reform rules
    # to the Montana payment for the reference month only.
    simulation = spm_unit.simulation
    prior, unit_month, unit_year = prior_reference_periods(simulation, application)
    explicit_prior = prior != unit_month and (
        has_input_for_period(simulation, "receives_tanf", prior)
        or has_input_for_period(simulation, "mt_tanf", prior)
    )
    payment_month = prior if explicit_prior else unit_month
    # When annual `tanf` is explicitly supplied as 0, suppress simulated TANF.
    tanf_zeroed = has_input_for_period(simulation, "tanf", payment_month.this_year) & (
        spm_unit("tanf", payment_month.this_year) <= 0
    )
    if payment_month != unit_month:
        tanf_zeroed = tanf_zeroed | (
            has_input_for_period(simulation, "tanf", unit_year)
            & (spm_unit("tanf", unit_year) <= 0)
        )
    has_prior_payment = (
        (spm_unit("mt_tanf", payment_month) > 0)
        if not explicit_prior
        or has_input_for_period(simulation, "mt_tanf", payment_month)
        else spm_unit.filled_array(False)
    )
    return spm_unit("receives_tanf", payment_month) | (
        ~tanf_zeroed
        & has_prior_payment
        & spm_unit("takes_up_tanf_if_eligible", unit_year)
        & (not parameters(payment_month).gov.hhs.tanf.abolish_tanf)
    )
