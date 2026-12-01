import numpy as np


# Core fills omitted cells with a variable's default. Reserve a finite value
# outside the range of dollar amounts so omitted cells differ from zeros.
UNENTERED_CAPITAL_LOSS_CARRYOVER = float(np.finfo(np.float32).min)
