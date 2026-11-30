from policyengine_us.model_api import *
from policyengine_us.tools.unemployment_compensation_inputs import validate_start_month


class _StartMonthInputArray(np.ndarray):
    """Validate the situation builder's axis values before assignment."""

    def __setitem__(self, key, value):
        super().__setitem__(key, validate_start_month(value))


class _ValidateStartMonthSituation:
    """Keep raw situation and axis values until validation."""

    def check_set_value(self, value):
        return super().check_set_value(validate_start_month(value).item())

    def default_array(self, array_size):
        return super().default_array(array_size).view(_StartMonthInputArray)


class unemployment_compensation_start_month(_ValidateStartMonthSituation, Variable):
    value_type = int
    entity = Person
    label = "Calendar month unemployment compensation receipt starts"
    definition_period = YEAR
    default_value = 0
    documentation = (
        "Calendar month (1 = January, 12 = December) in which the person's "
        "block of unemployment_compensation_months starts. Survey microdata "
        "report weeks unemployed but not the months they fall in, so the "
        "dataset build can assign a start month and store it here. "
        "The assignment is an allocation device, not observed timing. 0 "
        "means not supplied: in a household situation the start month then "
        "follows the person's position in their household (see "
        "is_receiving_unemployment_compensation). A dataset that supplies "
        "this column must give every person a month in every year it "
        "covers, or the simulation raises; for now, one without the column "
        "falls back to the start month the model used to hash from "
        "person_id. The value is not uprated, so a person keeps the same "
        "start month in every year. After editing inputs on a root simulation "
        "that already calculated receipt, call drop_computed_arrays before "
        "calculating receipt or an output that depends on it again."
    )
    reference = "https://www.ecfr.gov/current/title-7/subtitle-B/chapter-II/subchapter-C/part-273/section-273.7#p-273.7(b)(1)(v)"
