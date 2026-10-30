import sys
import os

from pyparsing import make_compressed_re

module_path = os.path.abspath(os.path.join('../../..'))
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

solar_data = dd.read_parquet('/datasets/test_predictions_1996_v1/test_predictions_1996_v1.parquet')
# solar_data = pd.read_parquet('/home/chuang/Projects/ephin-predict/datasets/test_predictions_1996_v1/test_predictions_1996_v1_center.parquet')

solar_data['A'] = np.expm1(solar_data['log1p_delta_A'])
solar_data['B'] = np.expm1(solar_data['log1p_delta_B'])
solar_data['C'] = np.expm1(solar_data['log1p_delta_C'])
solar_data['D'] = np.expm1(solar_data['log1p_delta_D'])
solar_data['E'] = np.expm1(solar_data['log1p_delta_E'])
solar_data['D_pred'] = np.expm1(solar_data['pred_log1p_delta_D'])
solar_data['E_pred'] = np.expm1(solar_data['pred_log1p_delta_E'])

# Let's filter out everything where A is 0 incase something bad happens
solar_data = solar_data[solar_data['A'] > 0]

solar_data['total_energy'] = solar_data[['A', 'B', 'C', 'D', 'E']].sum(axis=1)
solar_data['total_energy_pred'] = solar_data[['A', 'B', 'C', 'D_pred', 'E_pred']].sum(axis=1)

solar_data['log_a'] = np.log10(solar_data['A'])
solar_data['log_total'] = np.log10(solar_data['total_energy'])
solar_data['log_total_pred'] = np.log10(solar_data['total_energy_pred'])
solar_data['sum_log_pred'] = solar_data['log_a'] + solar_data['log_total_pred']

log_a = solar_data['log_a'].compute()
log_total = solar_data['log_total'].compute()

fig = plt.figure(layout='constrained')
fig.set_figheight(6.4)
fig.set_figwidth(4.8)

ax1 = fig.add_subplot(2, 2, 1, projection='scatter_density')
ax1.set_xlabel("REAL log total energy loss")
ax1.set_ylabel("log loss in A")
ax1.set_xlim(-1,2.6)
ax1.set_ylim(-2,1.6)
ax1.set_title('REAL energy loss')
# try a log normed density map
density1 = ax1.scatter_density(log_total, log_a, norm=norm, cmap=custom_cmap)
fig.colorbar(density1, ax=ax1, label='points per pixel')


plt.savefig('/outputs/graphs/random_forest_v1_real_predicted_corrected.png')
plt.close(fig)