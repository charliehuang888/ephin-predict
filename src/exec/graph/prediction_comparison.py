import sys
import os
module_path = os.path.abspath(os.path.join('../..'))
if module_path not in sys.path:
    sys.path.append(module_path)

from dask_ml.wrappers import ParallelPostFit
from src import file_io as fio
from src import calc
import dask.array as da
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
import matplotlib.pyplot as plt
import numpy as np
import dask.dataframe as dd
import hvplot.dask
import pandas as pd
import skops.io as sio
import warnings

import mpl_scatter_density # adds projection='scatter_density'
from matplotlib.colors import LinearSegmentedColormap
# Make the norm object to define the image stretch
from astropy.visualization import LogStretch
from astropy.visualization.mpl_normalize import ImageNormalize
norm = ImageNormalize(vmin=0., vmax=1000, stretch=LogStretch())

start_year = 1998
end_year = 2006
mode = 'both' # d, e, or both
salt = '' # salt for filename to prevent overwrite
model_file = '/home/chuang/Projects/ephin-predict/outputs/models/1996_RFE_center_v2.skops'

# filter out spammy bugged warning
warnings.filterwarnings(
    "ignore",
    message="`sklearn.utils.parallel.delayed` should be used with `sklearn.utils.parallel.Parallel`",
    category=UserWarning,
)


def graph_results(actual, predictions, year, mode, salt):
    if mode == 'd':
        actual = actual['delta_D']
        predictions = predictions['delta_D_pred']
    elif mode == 'e':
        actual = actual['delta_E']
        predictions = predictions['delta_E_pred']

    mae = mean_absolute_error(actual, predictions)
    mse = mean_squared_error(actual, predictions)
    r2 = r2_score(actual, predictions)

    if mode == 'd' or mode == 'e':
        fig = plt.figure(layout='constrained')
        fig.set_figheight(4)
        fig.set_figwidth(9)
        ax_plot = fig.add_subplot(1, 2, 1, projection='scatter_density')
        ax_plot.set_xlabel(f"actual loss in {mode}")
        ax_plot.set_xscale("log")
        ax_plot.set_ylabel(f"predicted loss in {mode}")
        ax_plot.set_yscale("log")
        ax_plot.set_title(f'real vs predicted loss in {mode} in {year}')
        # try a log normed density map
        density1 = ax_plot.scatter_density(actual, predictions, norm=norm, cmap='magma')

        m, b = np.polyfit(actual, predictions, 1)
        x_vals = np.array(ax_plot.get_xlim())
        ax_plot.plot(x_vals, x_vals * m + b)
        ax_plot.legend()

        fig.colorbar(density1, ax=ax_plot, label='points per pixel')

        ax_text = fig.add_subplot(1, 2, 2)
        ax_text.axis('off')
        ax_text.text(0, 0.95, f"Regression stats for mode {mode}", fontsize=12, fontweight='bold', va='top')
        ax_text.text(
            0, 0.82,
            f'mae: {mae}\nmse: {mse}\nr2:{r2}',
            fontsize=10, va='top', linespacing=1.5
        )

    else:
        fig = plt.figure(layout='constrained')
        fig.set_figheight(6.4)
        fig.set_figwidth(9.6)
        # d plot
        ax_d_plot = fig.add_subplot(2, 2, 1, projection='scatter_density')
        ax_d_plot.set_xlabel(f"actual loss in {mode}")
        ax_d_plot.set_xscale("log")
        ax_d_plot.set_ylabel(f"predicted loss in {mode}")
        ax_d_plot.set_yscale("log")
        ax_d_plot.set_title(f'real vs predicted loss in {mode} in {year}')
        # try a log normed density map
        density1 = ax_d_plot.scatter_density(actual[:,0], predictions[:,0], norm=norm, cmap='magma')
        fig.colorbar(density1, ax=ax_d_plot, label='points per pixel')

        m, b = np.polyfit(actual[:,0], predictions[:,0], 1)
        x_vals = np.array(ax_d_plot.get_xlim())
        ax_d_plot.plot(x_vals, x_vals * m + b, color='blue', label=f"Best Fit: y = {m:.2f}x + {b:.2f}")
        ax_d_plot.legend()

        ax_text = fig.add_subplot(2, 2, 2)
        ax_text.axis('off')
        ax_text.text(0, 0.95, f"Regression stats for mode {mode}", fontsize=12, fontweight='bold', va='top')
        ax_text.text(
            0, 0.82,
            f'mae: {mae}\nmse: {mse}\nr2:{r2}',
            fontsize=10, va='top', linespacing=1.5
        )


        # e plot
        ax_e_plot = fig.add_subplot(2, 2, 3, projection='scatter_density')
        ax_e_plot.set_xlabel(f"actual loss in {mode}")
        ax_e_plot.set_xscale("log")
        ax_e_plot.set_ylabel(f"predicted loss in {mode}")
        ax_e_plot.set_yscale("log")
        ax_e_plot.set_title(f'real vs predicted loss in {mode} in {year}')
        # try a log normed density map
        density1 = ax_e_plot.scatter_density(actual[:,1], predictions[:,1], norm=norm, cmap='magma')
        fig.colorbar(density1, ax=ax_e_plot, label='points per pixel')

        m, b = np.polyfit(actual[:,1], predictions[:,1], 1)
        x_vals = np.array(ax_e_plot.get_xlim())
        ax_e_plot.plot(x_vals, x_vals * m + b, color='blue', label=f"Best Fit: y = {m:.2f}x + {b:.2f}")
        ax_e_plot.legend()

        ax_text.axis('off')
        ax_text.text(0, 0.95, f"Regression stats for mode {mode}", fontsize=12, fontweight='bold', va='top')
        ax_text.text(
            0, 0.82,
            f'mae: {mae}\nmse: {mse}\nr2:{r2}',
            fontsize=10, va='top', linespacing=1.5
        )


    plt.savefig(f'/home/chuang/Projects/ephin-predict/outputs/graphs/energy_loss/actual_vs_model/actual_pred_{year}_{mode}_loss{'_' if salt else ''}{salt}.png')
    # plt.savefig('/outputs/graphs/random_forest_v2_sim_vs_real_center.png')
    plt.close(fig)






def generate_year_comparison(model, year, mode='both', salt=''):
    print(f'processing {year}: read + combine')
    # match the closest (backwards) sci row to phx row to apply ephin state to phx data for ml analysis
    dataframes = []
    for day in range(1, 367):
        sci_files = fio.get_data_files('sci', str(year), str(day))
        phx_files = fio.get_data_files('phx', str(year), str(day))

        # error logging for missing files
        missing_files = []
        if not sci_files:
            missing_files.append('sci')
        if not phx_files:
            missing_files.append('phx')
        if missing_files:
            print(f'mismatch/missing {','.join(missing_files)} file for day {day} of {year}')
            continue

        # hacky but there should only be at most one file per day
        sci_fp = sci_files[0]
        phx_fp = phx_files[0]

        # actually load the files
        try:
            sci_df = fio.read_sci(sci_fp)
            phx_df = fio.read_pha(phx_fp)

        except pd.errors.EmptyDataError, ValueError:
            continue

        else:
            combined = dd.merge_asof(
                phx_df,
                sci_df,
                on='ms_of_day',
                by=['year', 'day_of_year'],
                allow_exact_matches=True
            )
            dataframes.append(combined)

    joined_df = dd.concat(dataframes)
    print(f'processing {year}: calc loss')
    # calculate derived stats
    joined_df['delta_A'] = joined_df.apply(calc.calc_layer_loss, axis=1, sensor='a', meta=(None, 'float64'))
    joined_df['delta_B'] = joined_df.apply(calc.calc_layer_loss, axis=1, sensor='b', meta=(None, 'float64'))
    joined_df['delta_C'] = joined_df.apply(calc.calc_layer_loss, axis=1, sensor='c', meta=(None, 'float64'))
    joined_df['delta_D'] = joined_df.apply(calc.calc_layer_loss, axis=1, sensor='d', meta=(None, 'float64'))
    joined_df['delta_E'] = joined_df.apply(calc.calc_layer_loss, axis=1, sensor='e', meta=(None, 'float64'))

    print(f'processing {year}: filtering')
    if mode == 'd':
        joined_df = joined_df.query('delta_D > 0')
    elif mode == 'e':
        joined_df = joined_df.query('delta_E > 0')
    else:
        joined_df = joined_df.query('delta_D > 0 | delta_E > 0')

    print(f'processing {year}: calc log + 1 for model input')
    # logarithms (+1 due to possible zero values) of above for regression methods
    joined_df['log1p_delta_A'] = da.log1p(joined_df['delta_A'])
    joined_df['log1p_delta_B'] = da.log1p(joined_df['delta_B'])
    joined_df['log1p_delta_C'] = da.log1p(joined_df['delta_C'])
    joined_df = joined_df.map_partitions(lambda df: df.copy())
    joined_df.repartition(partition_size="100MB")

    model_input = joined_df[[
        'log1p_delta_A',
        'log1p_delta_B',
        'log1p_delta_C',
        'status_opp_err_frame',
        'status_fma',
        'status_fmb',
    ]].compute()

    print(f'processing {year}: predict')
    predictions_as_log1p = model.predict(model_input)

    print(f'processing {year}: convert back to energy loss')
    d_energy_loss = np.expm1(predictions_as_log1p[:, 0])
    e_energy_loss = np.expm1(predictions_as_log1p[:, 1])

    print(f'processing {year}: loading into memory')
    predictions = pd.DataFrame({"delta_D_pred": d_energy_loss, "delta_E_pred": e_energy_loss})
    actual = joined_df[['delta_D', 'delta_E']].compute()

    print(f'processing {year}: graph')
    graph_results(actual, predictions, year, mode, salt)

if __name__ == '__main__':
    for year_int in range(start_year, end_year + 1):
        unknown_types = sio.get_untrusted_types(file=model_file)
        model = sio.load(model_file, unknown_types)
        generate_year_comparison(model, year_int, mode=mode, salt=salt)