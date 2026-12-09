from policyengine_us.model_api import *


class social_security_retirement_data_year(Variable):
    value_type = int
    default_value = 0
    entity = Person
    definition_period = YEAR
    label = "Data year of the stored Social Security retirement benefit"
    documentation = "Pure supplied year of social_security_retirement_data_year_reported, the reported retirement benefit that the data-year projection starts from. Zero means none. No formula or uprating: a file for any scoring year carries it unchanged. The projection never infers a data year, and a data-year amount without one raises an error. On a dataset, scoring a year whose file gives an earlier data year raises where another year's file from that data year on gives a different positive data year."
