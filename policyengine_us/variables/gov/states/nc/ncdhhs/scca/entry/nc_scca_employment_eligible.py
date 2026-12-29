from policyengine_us.model_api import *


class nc_scca_employment_eligible(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Meets the NC SCCA employment need"
    reference = (
        "http://reports.oah.state.nc.us/ncac/title%2010a%20-%20health%20and%20human%20services/chapter%2010%20-%20subsidized%20child%20care/10a%20ncac%2010%20.0905.pdf",
        # PDF pages 5-8
        "https://policies.ncdhhs.gov/wp-content/uploads/Chapter-5-CN-25-3-Establishing-Need-and-Plan-of-Care.pdf#page=5",
        # PDF pages 19, 21-22, 27-28
        "https://policies.ncdhhs.gov/wp-content/uploads/FINAL-Chapter-7-Family-definition-and-determining-income-eligibility-08-05-24.pdf#page=19",
    )

    def formula(person, period, parameters):
        sources = parameters(
            period
        ).gov.states.nc.ncdhhs.scca.need.earned_income_sources
        year = period.this_year
        wages = person("nc_scca_is_working", period)
        has_paid_work = wages.copy()
        for source in sources:
            if source == "employment_income":
                continue
            business = person(source, year) != 0
            # A loss can show work, but a passive distribution cannot.
            if source == "rental_income":
                business &= person("is_self_employed", year)
            elif source == "partnership_income":
                business &= person("is_self_employed", year) | (
                    person("partnership_self_employment_net_earnings", year) != 0
                )
            has_paid_work |= business
        gross_receipts = person("nc_scca_self_employment_gross_receipts", period)
        startup = person("nc_scca_in_self_employment_startup", period)
        seasonal_variation = person(
            "nc_scca_in_self_employment_seasonal_variation", period
        )
        # Agency gross receipts replace net-income proxies for self-employment.
        has_documented_work = wages | (gross_receipts > 0)
        return (
            startup
            | seasonal_variation
            | where(gross_receipts >= 0, has_documented_work, has_paid_work)
        )
