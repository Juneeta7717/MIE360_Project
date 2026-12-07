import numpy as np
import simpy
import random

def kn_subset_selection(sim_class, policies, run_simulation, n_0=20, alpha = 0.05, delta=1, metric_idx = 0, max_problem = False, verbose = True, rng_seed=None, num_streams = 0):

    #######################################################
    # Take initial replications
    #######################################################

    result_list = [] # list of dicts, indexed by policy index
    # For each policy, sample initial replications
    for i in range(len(policies)):
        # Sample and extract key metric
        key_metric_list = []
        for j in range(n_0):
            env = simpy.Environment()
            sim = sim_class(env=env, **policies[i])
            if num_streams !=0:
                rng_streams = [random.Random(k + j * num_streams * 100) for k in range(num_streams)]
                res = run_simulation(env, sim, rng_streams= rng_streams)
            elif rng_seed is not None:
                res = run_simulation(env, sim, rng_seed=rng_seed+j)
            else:
                res = run_simulation(env, sim)
            key_metric_list.append(res[metric_idx])

        # Add to results
        result_list.append(key_metric_list)

    #######################################################
    # Compute some constants, the means, and the variances
    #######################################################

    # Compute Constants
    num_pol = len(policies)

    eta = 0.5 * ( (2*alpha/(num_pol-1))**(-2/(n_0-1)) -1 )
    h2 = 2 * eta * (n_0-1)

    r= n_0

    # More setup for KN
    # Compute Means
    means = np.mean(result_list, axis=1)

    # Hold Array of S2 vals
    S2 = np.zeros((num_pol,num_pol))

    # Compute S2 for each policy
    for i in range(len(policies)):
        for j in range(len(policies)):
            # compute S^2 between them, do so by iterating through results
            sum = 0
            for k in range(len(result_list[i])):
                sum += (result_list[i][k] - result_list[j][k] - (means[i] - means[j]))**2
            S2[i,j] = sum / (r-1)

    #######################################################
    # Begin policy elimination and running extra replications
    #######################################################

    # Begin KN
    active_policies = list(range(len(policies)))
    while True:
        temp_active = active_policies.copy()

        # Iterate through policies
        for i in temp_active:
            # Compute W_ih val
            for j in temp_active:
                # Compute W_ih val
                W_ij = (delta/(2*r)) * (h2 * S2[i,j] / delta**2 - r)
                W_ij = max(0, W_ij)

                # Eliminate policy I if it is sufficiently bad (if j is more than w_ij better)
                avg_i = np.mean(result_list[i])
                avg_j = np.mean(result_list[j])

                if (avg_i - avg_j > W_ij and not max_problem) or (avg_j - avg_i > W_ij and max_problem):
                    # Eliminate policy i
                    active_policies.remove(i)
                    if verbose:
                        print(f"Policy {i} eliminated after {r} replications")
                    break

        # Policy pruning has been completed, if only 1 remains, complete process
        if len(active_policies) == 1:
            break

        # Sample surviving policies and append to corresponding result list
        for i in active_policies:
            env = simpy.Environment()
            sim = sim_class(env=env, **policies[i])
            if num_streams !=0:
                rng_streams = [random.Random(k + r * num_streams * 100) for k in range(num_streams)]
                res = run_simulation(env, sim, rng_streams= rng_streams)
            elif rng_seed is not None:
                res = run_simulation(env, sim, rng_seed=rng_seed+r)
            else:
                res = run_simulation(env, sim)
            result_list[i].append(res[metric_idx])

        # Increment r and repeat
        r += 1

    # Return the best policy and its stats
    best_policy_index = active_policies[0]

    if verbose:
        print(f"Best Policy: {policies[best_policy_index]}")
        print(f"Mean: {np.mean(result_list[best_policy_index])}")

    return policies[best_policy_index], result_list[best_policy_index]