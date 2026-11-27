import numpy as np
import pandas as pd
import dask.array as da
import dask.dataframe as dd

from src import file_io as fio
from src import calc

print('read + combine')
# match the closest (backwards) sci row to phx row to apply ephin state to phx data for ml analysis
dataframes = []

'''
# debug time period
for year in range(1995, 1996):
    for day in range(250, 360):
        '''
# real time period
for year in range(1995, 1997):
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

print('calc loss')
# calculate derived stats
joined_df['delta_A'] = joined_df.apply(calc.calc_layer_loss, axis=1, sensor='a', meta=(None, 'float64'))
joined_df['delta_B'] = joined_df.apply(calc.calc_layer_loss, axis=1, sensor='b', meta=(None, 'float64'))
joined_df['delta_C'] = joined_df.apply(calc.calc_layer_loss, axis=1, sensor='c', meta=(None, 'float64'))
joined_df['delta_D'] = joined_df.apply(calc.calc_layer_loss, axis=1, sensor='d', meta=(None, 'float64'))
joined_df['delta_E'] = joined_df.apply(calc.calc_layer_loss, axis=1, sensor='e', meta=(None, 'float64'))

print('drop bad cols')
# drop any rows with bad data on these columns
delta_labels = ['delta_A', 'delta_B', 'delta_C', 'delta_D', 'delta_E']
joined_df = joined_df.dropna(how='any', subset=delta_labels)

print('filter zero value A loss')
# filter out anything where A = 0
joined_df = joined_df[joined_df['delta_A'] > 0]
joined_df.reset_index()

print('sum energy loss')
# sum total
joined_df['delta_total'] = joined_df[['delta_A', 'delta_B', 'delta_C', 'delta_D', 'delta_E']].sum(axis=1)

print('log vals for data cleanup')
# calc logs for filtering
joined_df['log_A']  = da.log10(joined_df['delta_A'])
joined_df['log_total']  = da.log10(joined_df['delta_total'])

# 'discard' data points where there is some kind of deflection. Models are getting very confused by these data points
# for a given rectangle with points ABCD, calc, for each point, whether said point is in the rectangle
def point_in_rect(points, rect_array):
    """
    points: (N, 2) numpy array of points
    a, b, d: (2,) array-like consecutive corners of the rectangle
    """
    A, B, D = np.asarray(rect_array)
    AB = B - A
    AD = D - A
    AP = points - A

    # Vectorized dot products
    ap_ab = np.dot(AP, AB)
    ap_ad = np.dot(AP, AD)

    ab_ab = np.dot(AB, AB)
    ad_ad = np.dot(AD, AD)

    return (0 <= ap_ab) & (ap_ab <= ab_ab) & (0 <= ap_ad) & (ap_ad <= ad_ad)

# define our boxes for correction
proton_box = np.asarray([[0.45, 0.5], [0.65, 0.7326], [1.75, -0.618]])
helium_box = np.asarray([[1.05, 1.15], [1.2, 1.3244], [2.35, 0.032]])

def is_electron(points, slope, intercept=0):
    return points[:,1] < (points[:,0] * slope + intercept)

print('box correction')
'''
partition_lengths = joined_df.map_partitions(len).compute().tolist()
points = joined_df[['log_total', 'log_A']].compute(optimize_graph=False).to_numpy()

is_electron = da.from_array(is_electron(points, slope=-0.86), chunks=(partition_lengths,))
is_proton = da.from_array(point_in_rect(points, proton_box), chunks=(partition_lengths,))
is_helium = da.from_array(point_in_rect(points, helium_box), chunks=(partition_lengths,))

index_to_use = joined_df.index
joined_df['is_electron'] = dd.from_dask_array(is_electron, index=index_to_use)
joined_df['is_proton'] = dd.from_dask_array(is_proton, index=index_to_use)
joined_df['is_helium'] = dd.from_dask_array(is_helium,  index=index_to_use)
'''

joined_df['is_electron'] = joined_df.map_partitions(
    lambda part: pd.Series(
        is_electron(part[['log_total', 'log_A']].to_numpy(), slope=-0.86),
        index=part.index
    ),
    meta=("is_electron", "bool")
)

joined_df['is_proton'] = joined_df.map_partitions(
    lambda part: pd.Series(
        point_in_rect(
            part[['log_total', 'log_A']].to_numpy(),
            proton_box
        ),
        index=part.index
    ),
    meta=("is_proton", "bool")
)

joined_df['is_helium'] = joined_df.map_partitions(
    lambda part: pd.Series(
        point_in_rect(
            part[['log_total', 'log_A']].to_numpy(),
            helium_box
        ),
        index=part.index
    ),
    meta=("is_helium", "bool")
)

joined_df = joined_df.query('is_electron == True | is_proton == True | is_helium == True')
# joined_df = joined_df.copy() # defrag

print('calc log + 1 for ml')
# logarithms (+1 due to possible zero values) of above for regression methods
joined_df['log1p_delta_A']  = da.log1p(joined_df['delta_A'])
joined_df['log1p_delta_B']  = da.log1p(joined_df['delta_B'])
joined_df['log1p_delta_C']  = da.log1p(joined_df['delta_C'])
joined_df['log1p_delta_D']  = da.log1p(joined_df['delta_D'])
joined_df['log1p_delta_E']  = da.log1p(joined_df['delta_E'])

print('calc angle class')
# bucket angle of particle path relative to detector
joined_df['angle_class'] = joined_df.apply(calc.incidence_angle_class, axis=1, meta=(None, 'int64'))


print('truncate to relevant columns')
joined_df = joined_df[[
    'log1p_delta_A',
    'log1p_delta_B',
    'log1p_delta_C',
    'log1p_delta_D',
    'log1p_delta_E',
    'status_opp_err_frame',
    'angle_class',
    'status_fma',
    'status_fmb',
]]


print('defrag')
joined_df = joined_df.repartition(partition_size='200MB')

print('saving as parquet')
dd.to_parquet(joined_df, '../../../datasets/ephin_1995_1996_v2/', overwrite=True)
