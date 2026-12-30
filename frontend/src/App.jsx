import { BrowserRouter, Link, Route, Routes } from "react-router-dom";
import { AuthProvider, GuestOnly, RequireAdmin, RequireAuth } from "./auth.jsx";
import AiReview from "./components/AiReview.jsx";
import Layout from "./components/Layout.jsx";
import AdminPage from "./pages/AdminPage.jsx";
import AuthPage from "./pages/AuthPage.jsx";
import DashboardPage from "./pages/DashboardPage.jsx";
import HistoryPage from "./pages/HistoryPage.jsx";
import ResultsPage from "./pages/ResultsPage.jsx";
import ScanPage from "./pages/ScanPage.jsx";

function NotFound() {
  return (
    <main className="page-width inner-page">
      <div className="page-heading">
        <div>
          <span className="section-kicker">404</span>
          <h1>Page not found</h1>
          <p>That page does not exist.</p>
        </div>
        <Link to="/" className="btn btn-primary">
          Back to Scan
        </Link>
      </div>
    </main>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <Routes>
          <Route element={<Layout />}>
            <Route element={<GuestOnly />}>
              <Route path="/login" element={<AuthPage mode="login" />} />
              <Route path="/register" element={<AuthPage mode="register" />} />
            </Route>

            <Route element={<RequireAuth />}>
              <Route path="/" element={<ScanPage />} />
              <Route
                path="/scans/:id"
                element={
                  <>
                    <ResultsPage />
                    <AiReview />
                  </>
                }
              />
              <Route path="/history" element={<HistoryPage />} />
              <Route path="/dashboard" element={<DashboardPage />} />

              <Route element={<RequireAdmin />}>
                <Route path="/admin" element={<AdminPage />} />
              </Route>
            </Route>

            <Route path="*" element={<NotFound />} />
          </Route>
        </Routes>
      </AuthProvider>
    </BrowserRouter>
  );
}
