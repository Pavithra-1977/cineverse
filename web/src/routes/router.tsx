import { createBrowserRouter } from "react-router";
import { NotFound, RouteCrash } from "@/components/States";
import { AdminHome } from "@/features/admin/AdminHome";
import { CorrectMoviePage } from "@/features/admin/CorrectMoviePage";
import { IssuePage, IssuesPage } from "@/features/admin/IssuesPage";
import {
  ActivityPage,
  AdminBookingsPage,
  AdminMoviesPage,
  AdminShowsPage,
  AdminTheatresPage,
} from "@/features/admin/MonitoringPages";
import { UsersPage } from "@/features/admin/UsersPage";
import { VendorDetailPage } from "@/features/admin/VendorDetailPage";
import { VendorsPage } from "@/features/admin/VendorsPage";
import { LoginPage } from "@/features/auth/LoginPage";
import { ProfilePage } from "@/features/auth/ProfilePage";
import { RegisterPage } from "@/features/auth/RegisterPage";
import { ResetPasswordPage } from "@/features/auth/ResetPasswordPage";
import { UpdatePasswordPage } from "@/features/auth/UpdatePasswordPage";
import { BookingPage } from "@/features/bookings/BookingPage";
import { BookingsPage } from "@/features/bookings/BookingsPage";
import { CheckoutPage } from "@/features/bookings/CheckoutPage";
import { HomePage } from "@/features/home/HomePage";
import { MovieDetailsPage } from "@/features/browse/MovieDetailsPage";
import { MovieListPage } from "@/features/browse/MovieListPage";
import { MovieShowsPage } from "@/features/browse/MovieShowsPage";
import { ShowDetailsPage } from "@/features/browse/ShowDetailsPage";
import { TheatreDetailsPage } from "@/features/browse/TheatreDetailsPage";
import { TheatreListPage } from "@/features/browse/TheatreListPage";
import { HelpPage } from "@/features/help/HelpPage";
import { SeatsPage } from "@/features/seats/SeatsPage";
import { AnalyticsPage } from "@/features/vendor/AnalyticsPage";
import { ApplyPage } from "@/features/vendor/ApplyPage";
import { LayoutPage } from "@/features/vendor/LayoutPage";
import { AddMoviePage, MoviePage } from "@/features/vendor/MoviePage";
import { MoviesPage } from "@/features/vendor/MoviesPage";
import { AddShowPage } from "@/features/vendor/AddShowPage";
import { ShowPage } from "@/features/vendor/ShowPage";
import { ShowsPage } from "@/features/vendor/ShowsPage";
import { AddTheatrePage, TheatrePage } from "@/features/vendor/TheatrePage";
import { TheatresPage } from "@/features/vendor/TheatresPage";
import { StatusPage } from "@/features/vendor/StatusPage";
import { VendorBookingsPage } from "@/features/vendor/VendorBookingsPage";
import { VendorHome } from "@/features/vendor/VendorHome";
import { SiteLayout } from "@/layouts/SiteLayout";
import { AdminLayout, VendorLayout } from "@/layouts/WorkspaceLayout";
import {
  OnlyLoggedOut,
  RequireAdmin,
  RequireApplicant,
  RequireApprovedVendor,
  RequireCustomer,
  RequireLogin,
  RequireWaitingVendor,
} from "./guards";

export const router = createBrowserRouter([
  {
    errorElement: <RouteCrash />,
    children: [
      {
        element: <SiteLayout />,
        children: [
          { path: "/", element: <HomePage /> },
          { path: "/movies", element: <MovieListPage /> },
          { path: "/movies/:id", element: <MovieDetailsPage /> },
          { path: "/movies/:id/shows", element: <MovieShowsPage /> },
          { path: "/theatres", element: <TheatreListPage /> },
          { path: "/theatres/:id", element: <TheatreDetailsPage /> },
          { path: "/shows/:id", element: <ShowDetailsPage /> },
          { path: "/shows/:id/seats", element: <SeatsPage /> },
          {
            element: <OnlyLoggedOut />,
            children: [
              { path: "/login", element: <LoginPage /> },
              { path: "/register", element: <RegisterPage /> },
              { path: "/vendor/login", element: <LoginPage vendor /> },
              { path: "/vendor/register", element: <RegisterPage vendor /> },
            ],
          },
          { path: "/reset-password", element: <ResetPasswordPage /> },
          { path: "/update-password", element: <UpdatePasswordPage /> },
          { element: <RequireLogin />, children: [
              { path: "/profile", element: <ProfilePage /> },
              { path: "/help", element: <HelpPage /> },
            ] },
          {
            element: <RequireCustomer />,
            children: [
              { path: "/checkout/:id", element: <CheckoutPage /> },
              { path: "/bookings", element: <BookingsPage /> },
              { path: "/bookings/:id", element: <BookingPage /> },
            ],
          },
          { element: <RequireApplicant />, children: [{ path: "/vendor/apply", element: <ApplyPage /> }] },
          { element: <RequireWaitingVendor />, children: [{ path: "/vendor/status", element: <StatusPage /> }] },
          { path: "*", element: <NotFound /> },
        ],
      },
      {
        element: <RequireApprovedVendor />,
        children: [
          {
            element: <VendorLayout />,
            children: [
              { path: "/vendor", element: <VendorHome /> },
              { path: "/vendor/theatres", element: <TheatresPage /> },
              { path: "/vendor/theatres/new", element: <AddTheatrePage /> },
              { path: "/vendor/theatres/:id", element: <TheatrePage /> },
              { path: "/vendor/screens/:id/layout", element: <LayoutPage /> },
              { path: "/vendor/movies", element: <MoviesPage /> },
              { path: "/vendor/movies/new", element: <AddMoviePage /> },
              { path: "/vendor/movies/:id", element: <MoviePage /> },
              { path: "/vendor/shows", element: <ShowsPage /> },
              { path: "/vendor/shows/new", element: <AddShowPage /> },
              { path: "/vendor/shows/:id", element: <ShowPage /> },
              { path: "/vendor/bookings", element: <VendorBookingsPage /> },
              { path: "/vendor/analytics", element: <AnalyticsPage /> },
            ],
          },
        ],
      },
      {
        element: <RequireAdmin />,
        children: [
          {
            element: <AdminLayout />,
            children: [
              { path: "/admin", element: <AdminHome /> },
              { path: "/admin/vendors", element: <VendorsPage /> },
              { path: "/admin/vendors/:id", element: <VendorDetailPage /> },
              { path: "/admin/users", element: <UsersPage /> },
              { path: "/admin/theatres", element: <AdminTheatresPage /> },
              { path: "/admin/movies", element: <AdminMoviesPage /> },
              { path: "/admin/movies/:id", element: <CorrectMoviePage /> },
              { path: "/admin/shows", element: <AdminShowsPage /> },
              { path: "/admin/bookings", element: <AdminBookingsPage /> },
              { path: "/admin/issues", element: <IssuesPage /> },
              { path: "/admin/issues/:id", element: <IssuePage /> },
              { path: "/admin/activity", element: <ActivityPage /> },
            ],
          },
        ],
      },
    ],
  },
]);
