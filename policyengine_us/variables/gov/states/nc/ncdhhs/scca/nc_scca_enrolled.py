from policyengine_us.model_api import *


class nc_scca_enrolled(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Currently enrolled in North Carolina Subsidized Child Care Assistance"
    definition_period = MONTH
    defined_for = StateCode.NC
    reference = (
        "http://reports.oah.state.nc.us/ncac/title%2010a%20-%20health%20and%20human%20services/chapter%2010%20-%20subsidized%20child%20care/10a%20ncac%2010%20.1002.pdf",
        "http://reports.oah.state.nc.us/ncac/title%2010a%20-%20health%20and%20human%20services/chapter%2010%20-%20subsidized%20child%20care/10a%20ncac%2010%20.1007.pdf",
        "https://policies.ncdhhs.gov/wp-content/uploads/FINAL-Chapter-7-Family-definition-and-determining-income-eligibility-08-05-24.pdf#page=2",
        "https://policies.ncdhhs.gov/wp-content/uploads/Chapter-11-BLACK-CN-26-06.pdf#page=32",
    )
    documentation = (
        "Enter true for the year or each month in an active 12-month "
        "certification or 12-month graduated phase-out period so the 85% "
        "state median income continuing limit applies across all "
        "age-eligible children. A blank or false month uses the initial "
        "federal poverty limits (200% FPL for children under 6 or with "
        "special needs; 133% FPL for other school-age children, capped at "
        "85% SMI). Adding a new child to an active case is tested against "
        "that child's initial FPL limit and is not modeled separately here; "
        "parent fees are computed from current countable income (matching "
        "graduated phase-out rather than a frozen mid-certification fee)."
    )

    def calculate_output(simulation, variable_name, period):
        return simulation.calculate(variable_name, period)
