import type { ComponentType } from "react";
import { createBrowserRouter } from "react-router";
import { NotFound, PageLoading, RouteCrash } from "@/components/States";
import { HomePage } from "@/features/home/HomePage";
import { SiteLayout } from "@/layouts/SiteLayout";
import {
  OnlyLoggedOut,
  RequireAdmin,
  RequireApplicant,
  RequireApprovedVendor,
  RequireCustomer,
  RequireLogin,
  RequireWaitingVendor,
} from "./guards";

/** Downloads a page's code only when someone opens it, so the first visit stays small. */
const page =
  <Name extends string>(load: () => Promise<Record<Name, ComponentType>>, name: Name) =>
  async () => ({ Component: (await load())[name] });

export const router = createBrowserRouter([
  {
    errorElement: <RouteCrash />,
    HydrateFallback: PageLoading,
    children: [
      {
        element: <SiteLayout />,
        children: [
          { path: "/", element: <HomePage /> },
          { path: "/movies", lazy: page(() => import("@/features/browse/MovieListPage"), "MovieListPage") },
          { path: "/movies/:id", lazy: page(() => import("@/features/browse/MovieDetailsPage"), "MovieDetailsPage") },
          { path: "/movies/:id/shows", lazy: page(() => import("@/features/browse/MovieShowsPage"), "MovieShowsPage") },
          { path: "/theatres", lazy: page(() => import("@/features/browse/TheatreListPage"), "TheatreListPage") },
          { path: "/theatres/:id", lazy: page(() => import("@/features/browse/TheatreDetailsPage"), "TheatreDetailsPage") },
          { path: "/shows/:id", lazy: page(() => import("@/features/browse/ShowDetailsPage"), "ShowDetailsPage") },
          { path: "/shows/:id/seats", lazy: page(() => import("@/features/seats/SeatsPage"), "SeatsPage") },
          {
            element: <OnlyLoggedOut />,
            children: [
              { path: "/login", lazy: page(() => import("@/features/auth/LoginPage"), "LoginPage") },
              { path: "/register", lazy: page(() => import("@/features/auth/RegisterPage"), "RegisterPage") },
              { path: "/vendor/login", lazy: page(() => import("@/features/auth/LoginPage"), "VendorLoginPage") },
              { path: "/vendor/register", lazy: page(() => import("@/features/auth/RegisterPage"), "VendorRegisterPage") },
            ],
          },
          { path: "/reset-password", lazy: page(() => import("@/features/auth/ResetPasswordPage"), "ResetPasswordPage") },
          { path: "/update-password", lazy: page(() => import("@/features/auth/UpdatePasswordPage"), "UpdatePasswordPage") },
          { element: <RequireLogin />, children: [
              { path: "/profile", lazy: page(() => import("@/features/auth/ProfilePage"), "ProfilePage") },
              { path: "/help", lazy: page(() => import("@/features/help/HelpPage"), "HelpPage") },
            ] },
          {
            element: <RequireCustomer />,
            children: [
              { path: "/checkout/:id", lazy: page(() => import("@/features/bookings/CheckoutPage"), "CheckoutPage") },
              { path: "/bookings", lazy: page(() => import("@/features/bookings/BookingsPage"), "BookingsPage") },
              { path: "/bookings/:id", lazy: page(() => import("@/features/bookings/BookingPage"), "BookingPage") },
            ],
          },
          { element: <RequireApplicant />, children: [{ path: "/vendor/apply", lazy: page(() => import("@/features/vendor/ApplyPage"), "ApplyPage") }] },
          { element: <RequireWaitingVendor />, children: [{ path: "/vendor/status", lazy: page(() => import("@/features/vendor/StatusPage"), "StatusPage") }] },
          { path: "*", element: <NotFound /> },
        ],
      },
      {
        element: <RequireApprovedVendor />,
        children: [
          {
            lazy: page(() => import("@/layouts/WorkspaceLayout"), "VendorLayout"),
            children: [
              { path: "/vendor", lazy: page(() => import("@/features/vendor/VendorHome"), "VendorHome") },
              { path: "/vendor/theatres", lazy: page(() => import("@/features/vendor/TheatresPage"), "TheatresPage") },
              { path: "/vendor/theatres/new", lazy: page(() => import("@/features/vendor/TheatrePage"), "AddTheatrePage") },
              { path: "/vendor/theatres/:id", lazy: page(() => import("@/features/vendor/TheatrePage"), "TheatrePage") },
              { path: "/vendor/screens/:id/layout", lazy: page(() => import("@/features/vendor/LayoutPage"), "LayoutPage") },
              { path: "/vendor/movies", lazy: page(() => import("@/features/vendor/MoviesPage"), "MoviesPage") },
              { path: "/vendor/movies/new", lazy: page(() => import("@/features/vendor/MoviePage"), "AddMoviePage") },
              { path: "/vendor/movies/:id", lazy: page(() => import("@/features/vendor/MoviePage"), "MoviePage") },
              { path: "/vendor/shows", lazy: page(() => import("@/features/vendor/ShowsPage"), "ShowsPage") },
              { path: "/vendor/shows/new", lazy: page(() => import("@/features/vendor/AddShowPage"), "AddShowPage") },
              { path: "/vendor/shows/:id", lazy: page(() => import("@/features/vendor/ShowPage"), "ShowPage") },
              { path: "/vendor/bookings", lazy: page(() => import("@/features/vendor/VendorBookingsPage"), "VendorBookingsPage") },
              { path: "/vendor/analytics", lazy: page(() => import("@/features/vendor/AnalyticsPage"), "AnalyticsPage") },
            ],
          },
        ],
      },
      {
        element: <RequireAdmin />,
        children: [
          {
            lazy: page(() => import("@/layouts/WorkspaceLayout"), "AdminLayout"),
            children: [
              { path: "/admin", lazy: page(() => import("@/features/admin/AdminHome"), "AdminHome") },
              { path: "/admin/vendors", lazy: page(() => import("@/features/admin/VendorsPage"), "VendorsPage") },
              { path: "/admin/vendors/:id", lazy: page(() => import("@/features/admin/VendorDetailPage"), "VendorDetailPage") },
              { path: "/admin/users", lazy: page(() => import("@/features/admin/UsersPage"), "UsersPage") },
              { path: "/admin/theatres", lazy: page(() => import("@/features/admin/MonitoringPages"), "AdminTheatresPage") },
              { path: "/admin/movies", lazy: page(() => import("@/features/admin/MonitoringPages"), "AdminMoviesPage") },
              { path: "/admin/movies/:id", lazy: page(() => import("@/features/admin/CorrectMoviePage"), "CorrectMoviePage") },
              { path: "/admin/shows", lazy: page(() => import("@/features/admin/MonitoringPages"), "AdminShowsPage") },
              { path: "/admin/bookings", lazy: page(() => import("@/features/admin/MonitoringPages"), "AdminBookingsPage") },
              { path: "/admin/issues", lazy: page(() => import("@/features/admin/IssuesPage"), "IssuesPage") },
              { path: "/admin/issues/:id", lazy: page(() => import("@/features/admin/IssuesPage"), "IssuePage") },
              { path: "/admin/activity", lazy: page(() => import("@/features/admin/MonitoringPages"), "ActivityPage") },
            ],
          },
        ],
      },
    ],
  },
]);
