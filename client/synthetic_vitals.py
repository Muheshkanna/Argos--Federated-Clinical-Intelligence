import numpy as np

def generate_vitals(n_patients, time_steps=24, condition_bias=None):
    """
    Generate synthetic ICU vitals time series.
    
    Returns: (n_patients, time_steps, 6) array
    Features: [heart_rate, bp_systolic, bp_diastolic, temperature, spo2, respiratory_rate]
    """
    np.random.seed(42)

    # Normal ranges
    baselines = {
        'heart_rate':        (75,  12),   # mean, std
        'bp_systolic':       (120, 15),
        'bp_diastolic':      (80,  10),
        'temperature':       (36.8, 0.4),
        'spo2':              (97,  1.5),
        'resp_rate':         (16,  3),
    }

    vitals = np.zeros((n_patients, time_steps, 6))

    for i, (key, (mean, std)) in enumerate(baselines.items()):
        # Random walk per patient over time
        for p in range(n_patients):
            start = np.random.normal(mean, std)
            walk = np.cumsum(np.random.normal(0, std * 0.1, time_steps))
            vitals[p, :, i] = np.clip(start + walk, mean - 3*std, mean + 3*std)

    # If biasing for a sick population (drift simulation)
    if condition_bias == 'pneumonia':
        vitals[:, :, 3] += np.random.uniform(0.5, 1.5)   # elevated temp
        vitals[:, :, 4] -= np.random.uniform(3, 8)        # lower spo2
        vitals[:, :, 5] += np.random.uniform(4, 8)        # higher resp rate

    return vitals.astype(np.float32)
