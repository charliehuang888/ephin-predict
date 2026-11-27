import sys
import os

module_path = os.path.abspath(os.path.join('../..'))
if module_path not in sys.path:
    sys.path.append(module_path)

import matplotlib.pyplot as plt
import numpy as np
import dask.dataframe as dd
import pandas as pd

from sklearn.metrics import mean_absolute_error, mean_squared_error, mean_absolute_percentage_error, r2_score

import mpl_scatter_density # adds projection='scatter_density'
from matplotlib.colors import LinearSegmentedColormap
# Make the norm object to define the image stretch
from astropy.visualization import LogStretch
from astropy.visualization.mpl_normalize import ImageNormalize
norm = ImageNormalize(vmin=0., vmax=1000, stretch=LogStretch())

custom_cmap = LinearSegmentedColormap.from_list('custom_cmap', [
    (0, 'white'),
    (1e-20, 'indigo'),
    (0.2, 'navy'),
    (0.4, 'springgreen'),
    (0.6, 'yellow'),
    (0.8, 'orange'),
    (1, 'red'),
], N=256)

solar_data = dd.read_parquet('/home/chuang/Projects/ephin-predict/datasets/ephin_1995_1996_v2/')

solar_data['A'] = np.expm1(solar_data['log1p_delta_A'])
solar_data['B'] = np.expm1(solar_data['log1p_delta_B'])
solar_data['C'] = np.expm1(solar_data['log1p_delta_C'])
solar_data['D'] = np.expm1(solar_data['log1p_delta_D'])
solar_data['E'] = np.expm1(solar_data['log1p_delta_E'])

# Let's filter out everything where A is 0 incase something bad happens
solar_data = solar_data[solar_data['A'] > 0]

solar_data['total_energy'] = solar_data[['A', 'B', 'C', 'D', 'E']].sum(axis=1)

solar_data['log_a'] = np.log10(solar_data['A'])
solar_data['log_total'] = np.log10(solar_data['total_energy'])

log_a = solar_data['log_a'].compute()
log_total = solar_data['log_total'].compute()

fig = plt.figure(layout='constrained')
fig.set_figheight(9.6)
fig.set_figwidth(12.8)

ax1 = fig.add_subplot(1, 1, 1, projection='scatter_density')
ax1.set_xlabel("REAL log total energy loss")
ax1.set_ylabel("log loss in A")
ax1.set_title('REAL energy loss')
# try a log normed density map
density1 = ax1.scatter_density(log_total, log_a, norm=norm, cmap='magma')
line_x = np.array([-1, 2.6])
ax1.plot(line_x, -0.86 * line_x, color='magenta', linewidth=2, label='correction threshold - proton')
ax1.plot(line_x, -0.86 * line_x + 1.3, color='magenta', linestyle='--', linewidth=2, label='correction threshold - helium')
ax1.plot([0.45, 0.65], [0.5, 0.791], color='magenta', linewidth=2)
ax1.plot([0.45, 1.75], [0.5, -0.618], color='magenta', linewidth=2)

ax1.plot([1.05, 1.2], [1.15, 1.3244], color='magenta', linewidth=2)
ax1.plot([1.05, 2.35], [1.15, 0.032], color='magenta', linewidth=2)

ax1.vlines(0.85, -0.5, 1, color='white', linestyle='--', linewidth=2, label='inflection point - proton C')
ax1.vlines(1.25, -0.75, 0.75, color='white', linestyle='--', linewidth=2, label='inflection point - proton D')
ax1.vlines(1.5, -1, 0.5, color='white', linestyle='--', linewidth=2, label='inflection point - proton E')

ax1.vlines(1.45, 0.5, 1.5, color='springgreen', linestyle='--', linewidth=2, label='inflection point - he C')
ax1.vlines(1.95, -0.25, 1.25, color='springgreen', linestyle='--', linewidth=2, label='inflection point - he D')
ax1.vlines(2.15, -0.5, 1, color='springgreen', linestyle='--', linewidth=2, label='inflection point - he E')

ax1.set_xlim(-1,2.6)
ax1.set_ylim(-2,1.6)


fig.colorbar(density1, ax=ax1, label='points per pixel')
fig.legend(loc="upper left")

fig.suptitle("1995-1996 data with proposed thresholds for correction")

# plt.savefig('/home/chuang/Projects/ephin-predict/outputs/graphs/random_forest_v1_sim_vs_realpng')
plt.savefig('/home/chuang/Projects/ephin-predict/outputs/graphs/data_1995_1996_proposed_corrections_v2.png')
plt.close(fig)