import numpy as np

class DMAP:
    """
    Discrete-time Markovian Arrival Process
    Characterized by matrices D0 (no arrivals) and D1 (one arrival)
    """
    def __init__(self, D0, D1):
        """
        Parameters:
        -----------
        D0 : np.ndarray
            Transition matrix with no arrivals (r x r)
        D1 : np.ndarray
            Transition matrix with one arrival (r x r)
        """
        self.D0 = np.array(D0)
        self.D1 = np.array(D1)
        self.r = D0.shape[0]  # Number of phases
        
        # Validate
        self._validate()
        
        # Calculate stationary distribution and arrival rate
        self.theta = self._calculate_stationary()
        self.lambda_rate = self._calculate_arrival_rate()
    
    def _validate(self):
        """Validate DMAP matrices"""
        # Check dimensions
        assert self.D0.shape == self.D1.shape, "D0 and D1 must have same dimensions"
        assert self.D0.shape[0] == self.D0.shape[1], "Matrices must be square"
        
        # Check if D = D0 + D1 is stochastic
        D = self.D0 + self.D1
        row_sums = np.sum(D, axis=1)
        assert np.allclose(row_sums, 1.0), "D0 + D1 must be stochastic (row sums = 1)"
        
        print("✓ DMAP matrices validated")
    
    def _calculate_stationary(self):
        """Calculate stationary distribution θ such that θD = θ, θe = 1"""
        D = self.D0 + self.D1
        
        # Solve θ(D - I) = 0 with constraint θe = 1
        # Using eigenvalue method
        eigenvalues, eigenvectors = np.linalg.eig(D.T)
        
        # Find eigenvector corresponding to eigenvalue 1
        idx = np.argmin(np.abs(eigenvalues - 1.0))
        theta = np.real(eigenvectors[:, idx])
        
        # Normalize
        theta = theta / np.sum(theta)
        
        return theta
    
    def _calculate_arrival_rate(self):
        """Calculate arrival rate λ = θ * D1 * e"""
        e = np.ones((self.r, 1))
        lambda_rate = self.theta @ self.D1 @ e
        return float(lambda_rate)
    
    def get_info(self):
        """Return DMAP information"""
        return {
            'num_phases': self.r,
            'arrival_rate': self.lambda_rate,
            'stationary_dist': self.theta
        }