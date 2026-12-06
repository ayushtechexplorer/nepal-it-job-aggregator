import { BrowserRouter, Route, Routes } from "react-router-dom";
import Layout from "./components/Layout";
import Applications from "./pages/Applications";
import Dashboard from "./pages/Dashboard";
import JobDetails from "./pages/JobDetails";
import SavedJobs from "./pages/SavedJobs";
import ScraperLogs from "./pages/ScraperLogs";
import Search from "./pages/Search";
import Sources from "./pages/Sources";

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<Layout />}>
          <Route path="/" element={<Dashboard />} />
          <Route path="/search" element={<Search />} />
          <Route path="/jobs/:id" element={<JobDetails />} />
          <Route path="/saved" element={<SavedJobs />} />
          <Route path="/applications" element={<Applications />} />
          <Route path="/sources" element={<Sources />} />
          <Route path="/logs" element={<ScraperLogs />} />
          <Route
            path="*"
            element={
              <div className="rounded-lg border border-stone-200 bg-white p-6 text-sm text-stone-600">
                Page not found.{" "}
                <a href="/" className="font-medium text-green-700 hover:underline">
                  Go to the dashboard
                </a>
                .
              </div>
            }
          />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}
