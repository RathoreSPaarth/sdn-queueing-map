import numpy as np

class PhaseType:
    """
    Phase-Type distribution for service times
    Represents service process with transient states and absorbing states
    """
    def __init__(self, initial_prob, transition_matrix, absorb_prob_miss, absorb_prob_hit):
        """
        Parameters:
        -----------
        initial_prob : np.ndarray
            Initial probability vector β or ρ (1 x m or 1 x k)
        transition_matrix : np.ndarray
            Transition matrix S or E among transient states (m x m or k x k)
        absorb_prob_miss : np.ndarray
            Absorption probabilities for table miss (m x 1 or k x 1)
        absorb_prob_hit : np.ndarray
            Absorption probabilities for table hit (m x 1 or k x 1)
        """
        self.beta = np.array(initial_prob)
        self.S = np.array(transition_matrix)
        self.S0 = np.array(absorb_prob_miss).reshape(-1, 1)
        self.S1 = np.array(absorb_prob_hit).reshape(-1, 1)
        self.m = self.S.shape[0]  # Number of phases (flow tables)
        
        # Validate
        self._validate()
        
        # Calculate service probability
        self.mu = self._calculate_service_rate()
    
    def _validate(self):
        """Validate Phase-Type distribution"""
        # Check dimensions
        assert len(self.beta) == self.m, "Initial prob dimension mismatch"
        assert self.S.shape == (self.m, self.m), "Transition matrix must be square"
        assert len(self.S0) == self.m, "Absorb prob (miss) dimension mismatch"
        assert len(self.S1) == self.m, "Absorb prob (hit) dimension mismatch"
        
        # Check probability constraints
        assert np.isclose(np.sum(self.beta), 1.0), "Initial probabilities must sum to 1"
        
        # Check row sums: S + S0 + S1 should sum to 1 (stochastic)
        row_sums = np.sum(self.S, axis=1) + self.S0.flatten() + self.S1.flatten()
        assert np.allclose(row_sums, 1.0), "Phase-type rows must sum to 1"
        
        print("✓ Phase-Type distribution validated")
    
    def _calculate_service_rate(self):
        """Calculate service rate μ = 1 / (β(I-S)^(-1)e)"""
        I = np.eye(self.m)
        e = np.ones((self.m, 1))
        
        mean_service_time = self.beta @ np.linalg.inv(I - self.S) @ e
        mu = 1.0 / float(mean_service_time)
        
        return mu
    
    def get_transition_matrix(self):
        """
        Return full transition probability matrix including absorbing states
        P = [S    S0   S1]
            [0    1    0 ]
            [0    0    1 ]
        """
        P = np.zeros((self.m + 2, self.m + 2))
        P[:self.m, :self.m] = self.S
        P[:self.m, self.m] = self.S0.flatten()
        P[:self.m, self.m+1] = self.S1.flatten()
        P[self.m, self.m] = 1.0  # Absorbing state (miss)
        P[self.m+1, self.m+1] = 1.0  # Absorbing state (hit)
        
        return P
    
    def get_info(self):
        """Return Phase-Type information"""
        return {
            'num_phases': self.m,
            'service_rate': self.mu,
            'initial_prob': self.beta
        }