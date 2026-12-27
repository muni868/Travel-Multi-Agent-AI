/**
 * App.jsx — Root router.
 *
 * Protected routes redirect to /login if no JWT is stored.
 * Route layout:
 *   /login              → Login page (public)
 *   /plan               → Trip request form (protected)
 *   /progress/:tripId   → Live agent progress (protected)
 *   /result/:tripId     → Itinerary result (protected)
 *   /trips              → Saved trips list (protected)
 *   /                   → Redirect to /plan or /login
 */

import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { AuthProvider, useAuth } from './contexts/AuthContext';

import Login           from './pages/Login';
import TripRequest     from './pages/TripRequest';
import LiveProgress    from './pages/LiveProgress';
import ItineraryResult from './pages/ItineraryResult';
import SavedTrips      from './pages/SavedTrips';

// Guard: redirect to /login if not authenticated.
function Protected({ children }) {
  const { user } = useAuth();
  return user ? children : <Navigate to="/login" replace />;
}

function AppRoutes() {
  const { user } = useAuth();
  return (
    <Routes>
      <Route path="/login"            element={user ? <Navigate to="/plan" /> : <Login />} />
      <Route path="/plan"             element={<Protected><TripRequest /></Protected>} />
      <Route path="/progress/:tripId" element={<Protected><LiveProgress /></Protected>} />
      <Route path="/result/:tripId"   element={<Protected><ItineraryResult /></Protected>} />
      <Route path="/trips"            element={<Protected><SavedTrips /></Protected>} />
      <Route path="/"                 element={<Navigate to={user ? '/plan' : '/login'} />} />
      <Route path="*"                 element={<Navigate to="/" />} />
    </Routes>
  );
}

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <AppRoutes />
      </BrowserRouter>
    </AuthProvider>
  );
}
