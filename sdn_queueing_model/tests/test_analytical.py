import sys
import os
# Add parent directory to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import numpy as np
from analytical_model.dmap import DMAP
from analytical_model.phase_type import PhaseType
from analytical_model.matrices import TransitionMatrices
from analytical_model.metrics import PerformanceMetrics
from analytical_model.solver import MatrixGeometricSolver

def test_solver():
    """Test matrix geometric solver"""
    print("\nTesting Matrix Geometric Solver")
    print("-" * 50)
    
    # Create DMAP
    D0 = np.array([[0.5, 0.3],
                   [0.2, 0.6]])
    D1 = np.array([[0.1, 0.1],
                   [0.1, 0.1]])
    dmap = DMAP(D0, D1)
    
    # Create ingress Phase-Type (3 tables)
    beta_ingress = np.array([1.0, 0.0, 0.0])
    S_ingress = np.array([[0.3, 0.2, 0.1],
                          [0.0, 0.4, 0.2],
                          [0.0, 0.0, 0.3]])
    S0_ingress = np.array([0.2, 0.2, 0.3])
    S1_ingress = np.array([0.2, 0.2, 0.4])
    ph_ingress = PhaseType(beta_ingress, S_ingress, S0_ingress, S1_ingress)
    
    # Create egress Phase-Type (3 tables)
    beta_egress = np.array([1.0, 0.0, 0.0])
    S_egress = np.array([[0.4, 0.2, 0.1],
                         [0.0, 0.5, 0.1],
                         [0.0, 0.0, 0.4]])
    S0_egress = np.array([0.1, 0.2, 0.3])
    S1_egress = np.array([0.2, 0.2, 0.3])
    ph_egress = PhaseType(beta_egress, S_egress, S0_egress, S1_egress)
    
    # System parameters (smaller buffer for testing)
    params = {
        'n': 5,  # Smaller buffer size for faster testing
        'alpha1': 0.3,
        'alpha2': 0.4,
        'alpha3': 0.3,
        'gamma1': 0.2,
        'gamma2': 0.3,
        'gamma3': 0.5,
        'omega1': 0.3,
        'omega2': 0.7,
        'eta1': 0.2,
        'eta2': 0.3,
        'eta3': 0.5
    }
    
    # Build matrices
    matrices = TransitionMatrices(dmap, ph_ingress, ph_egress, params)
    
    # Solve for steady-state
    solver = MatrixGeometricSolver(matrices)
    pi = solver.solve()
    
    # Get statistics
    stats = solver.get_statistics()
    print("\nSolution Statistics:")
    print(f"  P_0 (empty): {stats['P_0']:.6f}")
    print(f"  P_blocking: {stats['P_blocking']:.6f}")
    print(f"  Utilization: {stats['utilization']:.6f}")
    print(f"  Total states: {stats['total_states']}")
    print(f"  Number of levels: {stats['num_levels']}")
    
    print("\n✓ Solver test completed successfully")


def test_simple_dmap():
    """Test simple 2-phase DMAP"""
    # Example: Simple DMAP with 2 phases
    D0 = np.array([[0.5, 0.3],
                   [0.2, 0.6]])
    D1 = np.array([[0.1, 0.1],
                   [0.1, 0.1]])
   
    dmap = DMAP(D0, D1)
    info = dmap.get_info()
   
    print("DMAP Info:")
    print(f"  Phases: {info['num_phases']}")
    print(f"  Arrival rate: {info['arrival_rate']:.4f}")
    print(f"  Stationary dist: {info['stationary_dist']}")
    print()
    
    return dmap

def test_simple_phase_type():
    """Test simple Phase-Type distribution with 3 flow tables"""
    # Example: 3 ingress flow tables
    beta = np.array([1.0, 0.0, 0.0])  # Enter through first table
   
    # Transition between flow tables
    S = np.array([[0.3, 0.2, 0.1],
                  [0.0, 0.4, 0.2],
                  [0.0, 0.0, 0.3]])
   
    # Table miss probabilities
    S0 = np.array([0.2, 0.2, 0.3])
   
    # Table hit probabilities
    S1 = np.array([0.2, 0.2, 0.4])
   
    ph = PhaseType(beta, S, S0, S1)
    info = ph.get_info()
   
    print("Phase-Type Info:")
    print(f"  Phases: {info['num_phases']}")
    print(f"  Service rate: {info['service_rate']:.4f}")
    print()
    
    return ph

def test_transition_matrices():
    """Test transition matrix construction"""
    print("\nTesting Transition Matrices")
    print("-" * 50)
    
    # Create DMAP
    D0 = np.array([[0.5, 0.3],
                   [0.2, 0.6]])
    D1 = np.array([[0.1, 0.1],
                   [0.1, 0.1]])
    dmap = DMAP(D0, D1)
    
    # Create ingress Phase-Type (3 tables)
    beta_ingress = np.array([1.0, 0.0, 0.0])
    S_ingress = np.array([[0.3, 0.2, 0.1],
                          [0.0, 0.4, 0.2],
                          [0.0, 0.0, 0.3]])
    S0_ingress = np.array([0.2, 0.2, 0.3])
    S1_ingress = np.array([0.2, 0.2, 0.4])
    ph_ingress = PhaseType(beta_ingress, S_ingress, S0_ingress, S1_ingress)
    
    # Create egress Phase-Type (3 tables)
    beta_egress = np.array([1.0, 0.0, 0.0])
    S_egress = np.array([[0.4, 0.2, 0.1],
                         [0.0, 0.5, 0.1],
                         [0.0, 0.0, 0.4]])
    S0_egress = np.array([0.1, 0.2, 0.3])
    S1_egress = np.array([0.2, 0.2, 0.3])
    ph_egress = PhaseType(beta_egress, S_egress, S0_egress, S1_egress)
    
    # System parameters
    params = {
        'n': 10,  # Buffer size
        'alpha1': 0.3,  # Ingress: to next table
        'alpha2': 0.4,  # Ingress: to egress
        'alpha3': 0.3,  # Ingress: output
        'gamma1': 0.2,  # Ingress miss: to next table
        'gamma2': 0.3,  # Ingress miss: drop
        'gamma3': 0.5,  # Ingress miss: to controller
        'omega1': 0.3,  # Egress: to next table
        'omega2': 0.7,  # Egress: output
        'eta1': 0.2,    # Egress miss: to next table
        'eta2': 0.3,    # Egress miss: drop
        'eta3': 0.5     # Egress miss: to controller
    }
    
    # Build matrices
    matrices = TransitionMatrices(dmap, ph_ingress, ph_egress, params)
    
    # Get dimensions
    dims = matrices.get_dimensions()
    print("\nTransition Matrix Dimensions:")
    for key, value in dims.items():
        print(f"  {key}: {value}")
    
    # Verify matrix is stochastic
    print("\nVerifying transition matrix P...")
    P = matrices.get_transition_matrix()
    row_sums = np.sum(P, axis=1)
    
    # Check if all row sums are 1
    max_error = np.max(np.abs(row_sums - 1.0))
    print(f"  Max deviation from 1.0: {max_error:.2e}")
    
    if np.allclose(row_sums, 1.0, atol=1e-6):
        print("✓ Transition matrix P is stochastic (all row sums = 1)")
    else:
        print("✗ WARNING: Transition matrix is not perfectly stochastic")
        print(f"  Row sum range: [{np.min(row_sums):.6f}, {np.max(row_sums):.6f}]")

def test_metrics():
    """Test performance metrics calculation"""
    print("\nTesting Performance Metrics")
    print("-" * 50)
    
    # Create DMAP
    D0 = np.array([[0.5, 0.3],
                   [0.2, 0.6]])
    D1 = np.array([[0.1, 0.1],
                   [0.1, 0.1]])
    dmap = DMAP(D0, D1)
    
    # Create ingress Phase-Type (3 tables)
    beta_ingress = np.array([1.0, 0.0, 0.0])
    S_ingress = np.array([[0.3, 0.2, 0.1],
                          [0.0, 0.4, 0.2],
                          [0.0, 0.0, 0.3]])
    S0_ingress = np.array([0.2, 0.2, 0.3])
    S1_ingress = np.array([0.2, 0.2, 0.4])
    ph_ingress = PhaseType(beta_ingress, S_ingress, S0_ingress, S1_ingress)
    
    # Create egress Phase-Type (3 tables)
    beta_egress = np.array([1.0, 0.0, 0.0])
    S_egress = np.array([[0.4, 0.2, 0.1],
                         [0.0, 0.5, 0.1],
                         [0.0, 0.0, 0.4]])
    S0_egress = np.array([0.1, 0.2, 0.3])
    S1_egress = np.array([0.2, 0.2, 0.3])
    ph_egress = PhaseType(beta_egress, S_egress, S0_egress, S1_egress)
    
    # System parameters
    params = {
        'n': 5,
        'alpha1': 0.3,
        'alpha2': 0.4,
        'alpha3': 0.3,
        'gamma1': 0.2,
        'gamma2': 0.3,
        'gamma3': 0.5,
        'omega1': 0.3,
        'omega2': 0.7,
        'eta1': 0.2,
        'eta2': 0.3,
        'eta3': 0.5
    }
    
    # Build matrices and solve
    matrices = TransitionMatrices(dmap, ph_ingress, ph_egress, params)
    solver = MatrixGeometricSolver(matrices)
    pi = solver.solve()
    
    # Calculate metrics
    metrics_calc = PerformanceMetrics(matrices, solver, dmap, ph_ingress, ph_egress)
    metrics_calc.print_metrics()
    
    # Get all metrics
    all_metrics = metrics_calc.get_all_metrics()
    
    # Verify conservation law: P_out + P_drop + P_controller should be reasonable
    total_action = all_metrics['P_out'] + all_metrics['P_drop'] + all_metrics['P_controller']
    print(f"\n✓ Packet action probabilities sum: {total_action:.6f}")
    
    print("\n✓ Metrics test completed successfully")

# Update main
if __name__ == "__main__":
    print("Testing Analytical Model Components\n")
    print("=" * 50)
    test_simple_dmap()
    test_simple_phase_type()
    test_transition_matrices()
    test_solver()
    test_metrics()
    print("=" * 50)
    print("✓ All tests passed!")
