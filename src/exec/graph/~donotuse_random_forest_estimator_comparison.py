import sys
import os

from pyparsing import make_compressed_re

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

solar_data = dd.read_parquet('/datasets/test_predictions_1996_v2/test_predictions_1996_v2.parquet')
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

'''
if E is close to 0 we don't want to correct anything
if the total energy is too small we don't want to correct anything
if the correction is too big we also reject it 
'''
meta_dict = {'E_cor': 'float64', 'log_total_cor': 'float64', 'total_energy_cor': 'float64'}
cols = list(meta_dict.keys())
def e_correction(row):
    if row['E_pred'] < 1e-1:
        return pd.Series([row['E_pred'], row['log_total_pred'], row['total_energy_pred']], index=cols)
    elif row['sum_log_pred'] <= 0.7:
        return pd.Series([row['E_pred'], row['log_total_pred'], row['total_energy_pred']],index=cols)
    else:
        log_p_total = -1.16 * (row['log_a'] - 1)
        log_he_total = -1.16 * (row['log_a'] - 2.1)
        dist_p = abs(row['log_total_pred'] - log_p_total)
        dist_he = abs(row['log_total_pred'] - log_he_total)
        log_change = min(dist_p, dist_he)
        if log_change > 0.5:
            return pd.Series([row['E_pred'], row['log_total_pred'], row['total_energy_pred']],index=cols)

        log_total_cor = log_he_total if abs(dist_he) < abs(dist_p) else log_p_total
        total_pred_corrected = np.power(10, log_total_cor)

        correction_amount = total_pred_corrected - row['total_energy_pred']
        corrected_e = row['E_pred'] + correction_amount

        return pd.Series([corrected_e, log_total_cor, total_pred_corrected], index=cols)


cor_cols = solar_data.apply(e_correction, axis=1, meta=meta_dict).compute()
print(cor_cols)
solar_data = dd.concat([solar_data, cor_cols], axis=1)

# check regression stats after correction
y_test = solar_data[['D', 'E']].compute()
y_pred = solar_data[['D_pred', 'E_pred']].compute()
d_pred = solar_data['D_pred'].compute()
e_cor = solar_data['E_cor'].compute()
print(type(d_pred))
print(type(e_cor))
y_pred_corrected = pd.concat([d_pred, e_cor], axis=1)

mae = mean_absolute_error(y_test, y_pred)
mse = mean_squared_error(y_test, y_pred)
r2= r2_score(y_test, y_pred)

mae_cor = mean_absolute_error(y_test, y_pred_corrected)
mse_cor = mean_squared_error(y_test,  y_pred_corrected)
r2_cor = r2_score(y_test, y_pred_corrected)

with open('../../../outputs/models/1996_RFE_CORRECTED_v2_error.txt', 'w') as f:
    f.write('Error on both predictions in MeV BEFORE CORRECTIONS\n')
    f.write(f'mean absolute error {mae}\n')
    f.write(f'mean squared error {mse}\n')
    f.write(f'r^2 coefficient of determination {r2}\n')
    f.write('\n')

    f.write('Error on both predictions in MeV AFTER CORRECTIONS\n')
    f.write(f'mean absolute error {mae_cor}\n')
    f.write(f'mean squared error {mse_cor}\n')
    f.write(f'r^2 coefficient of determination {r2_cor}\n')
    f.write('\n')

log_a = solar_data['log_a'].compute()
log_total = solar_data['log_total'].compute()
log_total_pred = solar_data['log_total_pred'].compute()
log_total_pred_cor = solar_data['log_total_cor'].compute()

fig = plt.figure(layout='constrained')
fig.set_figheight(6.4)
fig.set_figwidth(9.6)

ax1 = fig.add_subplot(2, 2, 1, projection='scatter_density')
ax1.set_xlabel("REAL log total energy loss")
ax1.set_ylabel("log loss in A")
ax1.set_xlim(-1,2.6)
ax1.set_ylim(-2,1.6)
ax1.set_title('REAL energy loss')
# try a log normed density map
density1 = ax1.scatter_density(log_total, log_a, norm=norm, cmap=custom_cmap)
fig.colorbar(density1, ax=ax1, label='points per pixel')

ax2 = fig.add_subplot(2, 2, 2, projection='scatter_density')
ax2.set_xlabel("PREDICTED log total energy loss")
ax2.set_ylabel("log loss in A")
ax2.set_xlim(-1,2.6)
ax2.set_ylim(-2,1.6)
ax2.set_title('Predicted energy loss')
density2 = ax2.scatter_density(log_total_pred, log_a, norm=norm, cmap=custom_cmap)
fig.colorbar(density2, ax=ax2, label='points per pixel')
line_x = np.array([-1, 2.6])
ax2.plot(line_x, -line_x + 0.7, color='red', linestyle='--', linewidth=2, label='correction threshold')

ax3 = fig.add_subplot(2, 2, 3, projection='scatter_density')
ax3.set_xlabel("CORRECTED + PREDICTED log total energy loss")
ax3.set_ylabel("log loss in A")
ax3.set_xlim(-1,2.6)
ax3.set_ylim(-2,1.6)
ax3.set_title('Corrected and Predicted energy loss')
density3 = ax3.scatter_density(log_total_pred_cor, log_a, norm=norm, cmap=custom_cmap)
fig.colorbar(density3, ax=ax3, label='points per pixel')
line_x = np.array([-1, 2.6])
ax3.plot(line_x, -line_x + 0.7, color='red', linestyle='--', linewidth=2, label='correction threshold')

fig.suptitle("Actual, Predicted, and Corrected Predicted energy loss")

# plt.savefig('/home/chuang/Projects/ephin-predict/outputs/graphs/random_forest_v1_sim_vs_realpng')
plt.savefig('/outputs/graphs/random_forest_v2_real_predicted_corrected.png')
plt.close(fig)