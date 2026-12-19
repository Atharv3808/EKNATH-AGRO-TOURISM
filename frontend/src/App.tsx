import { Navigate, Outlet, Route, Routes, useLocation } from "react-router-dom";
import { AuthProvider, useAuth } from "./context/AuthContext";
import { ToastProvider } from "./components/ui";
import { Layout } from "./components/Layout";
import { LoginPage } from "./pages/LoginPage";
import { DashboardPage } from "./pages/DashboardPage";
import { EasyModePage } from "./pages/EasyModePage";
import { QuickBillPage } from "./pages/QuickBillPage";
import { InvoicesPage } from "./pages/InvoicesPage";
import { BillingWorkspacePage } from "./pages/BillingWorkspacePage";
import { InvoiceDetailPage } from "./pages/InvoiceDetailPage";
import { BookingsDashboardPage } from "./pages/BookingsDashboardPage";
import { BookingFormPage } from "./pages/BookingFormPage";
import { BookingDetailPage } from "./pages/BookingDetailPage";
import { BookingCalendarPage } from "./pages/BookingCalendarPage";
import { ResourceAvailabilityPage } from "./pages/ResourceAvailabilityPage";
import { CustomersPage } from "./pages/CustomersPage";
import { ServicesPage } from "./pages/ServicesPage";
import { PaymentsPage } from "./pages/PaymentsPage";
import { ExpensesPage } from "./pages/ExpensesPage";
import { VendorsPage } from "./pages/VendorsPage";
import { ReportsPage, SettingsPage } from "./pages/ReportsAndSettingsPages";

function RequireAuth() {
  const { isAuthenticated, isLoading } = useAuth();
  const location = useLocation();
  if (isLoading) return <div role="status" className="min-h-screen grid place-items-center">Checking your session…</div>;
  if (!isAuthenticated) return <Navigate to="/login" replace state={{ from: location.pathname + location.search }} />;
  return <Outlet />;
}

export function App() {
  return (
    <AuthProvider>
      <ToastProvider>
        <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route element={<RequireAuth />}>
        <Route element={<Layout />}>
          <Route path="/" element={<DashboardPage />} />
          <Route path="/easy" element={<EasyModePage />} />
          <Route path="/quick-bill" element={<QuickBillPage />} />
          <Route path="/invoices" element={<InvoicesPage />} />
          <Route path="/invoices/new" element={<BillingWorkspacePage />} />
          <Route path="/invoices/:id" element={<InvoiceDetailPage />} />
          <Route path="/bookings" element={<BookingsDashboardPage />} />
          <Route path="/bookings/new" element={<BookingFormPage />} />
          <Route path="/bookings/:id/edit" element={<BookingFormPage />} />
          <Route path="/bookings/calendar" element={<BookingCalendarPage />} />
          <Route path="/bookings/availability" element={<ResourceAvailabilityPage />} />
          <Route path="/bookings/:id" element={<BookingDetailPage />} />
          <Route path="/customers" element={<CustomersPage />} />
          <Route path="/services" element={<ServicesPage />} />
          <Route path="/payments" element={<PaymentsPage />} />
          <Route path="/expenses" element={<ExpensesPage />} />
          <Route path="/vendors" element={<VendorsPage />} />
          <Route path="/reports" element={<ReportsPage />} />
          <Route path="/settings" element={<SettingsPage />} />
        </Route>
        </Route>
        <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </ToastProvider>
    </AuthProvider>
  );
}

export default App;
