export type Role = "USER" | "VENDOR" | "ADMIN";
export type VendorStatus = "PENDING" | "APPROVED" | "REJECTED" | "SUSPENDED";

export interface Me {
  id: string;
  email: string;
  full_name: string;
  phone: string | null;
  city_id: string | null;
  role: Role;
  vendor_status: VendorStatus | null;
  home_path: string;
}

export interface City {
  id: string;
  name: string;
  state: string;
  latitude: number;
  longitude: number;
}

export interface VendorFile {
  id: string;
  file_name: string;
  content_type: string;
  size_bytes: number;
  uploaded_at: string;
}

export interface Application {
  business_name: string;
  business_address: string;
  phone: string | null;
  status: VendorStatus;
  status_reason: string | null;
  submitted_at: string;
  reviewed_at: string | null;
  documents: VendorFile[];
}

export interface VendorDashboard {
  business_name: string;
  theatres: number;
  screens: number;
  shows: number;
  bookings: number;
  tickets_sold: number;
  revenue_paise: number;
  upcoming_shows: UpcomingShow[];
  recent_bookings: SoldBooking[];
}

export interface AdminDashboard {
  customers: number;
  vendors: number;
  pending_vendors: number;
  theatres: number;
  movies: number;
  upcoming_shows: number;
  confirmed_bookings: number;
  open_issues: number;
}

export interface AdminUser {
  id: string;
  email: string;
  full_name: string;
  role: Role;
  is_active: boolean;
  created_at: string;
}

export interface VendorSummary {
  id: string;
  business_name: string;
  owner_name: string;
  email: string;
  status: VendorStatus;
  submitted_at: string;
}

export interface VendorDetail extends VendorSummary {
  phone: string | null;
  business_address: string;
  status_reason: string | null;
  reviewed_at: string | null;
  documents: VendorFile[];
  history: { action: string; by: string; reason: string | null; at: string }[];
}

export interface Page<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}

// ---------- vendor tools ----------

export type SeatCategory = "SILVER" | "GOLD" | "PLATINUM" | "RECLINER";
export type ShowStatus = "SCHEDULED" | "CLOSED" | "CANCELLED";
/** Prices in paise for each seat type the screen has. */
export type Prices = Partial<Record<SeatCategory, number>>;

export interface Options {
  genres: string[];
  languages: string[];
  formats: string[];
  age_ratings: string[];
  screen_types: string[];
  facilities: string[];
}

export interface TheatreSummary {
  id: string;
  name: string;
  city: string;
  address: string;
  is_active: boolean;
  screens: number;
  upcoming_shows: number;
}

export interface ScreenInfo {
  id: string;
  name: string;
  screen_type: string;
  seat_count: number;
  categories: SeatCategory[];
}

export interface MovieRef {
  id: string;
  title: string;
  languages: string[];
  formats: string[];
  duration_min: number;
  release_date: string;
}

export interface Theatre {
  id: string;
  name: string;
  city_id: string;
  city: string;
  address: string;
  latitude: number;
  longitude: number;
  facilities: string[];
  is_active: boolean;
  screens: ScreenInfo[];
  movies: MovieRef[];
}

export interface LayoutRow {
  label: string;
  category: SeatCategory;
  /** true is a seat, false is a gap such as an aisle. */
  cells: boolean[];
}

export interface ScreenDetail extends ScreenInfo {
  theatre_id: string;
  theatre_name: string;
  layout: LayoutRow[];
  locked: boolean;
}

export interface MovieSummary extends MovieRef {
  age_rating: string;
  genres: string[];
  poster_url: string | null;
  mine: boolean;
}

export interface Credit {
  kind: "CAST" | "CREW";
  person_name: string;
  credited_as: string;
}

export interface Movie extends MovieSummary {
  description: string;
  trailer_url: string | null;
  credits: Credit[];
}

export interface Show {
  id: string;
  movie_id: string;
  movie_title: string;
  theatre_id: string;
  theatre_name: string;
  screen_id: string;
  screen_name: string;
  language: string;
  format: string;
  starts_at: string;
  ends_at: string;
  status: ShowStatus;
  prices: Prices;
  seats: number;
  sold: number;
}

export interface ShowDetail extends Show {
  has_bookings: boolean;
  movie_languages: string[];
  movie_formats: string[];
}

// ---------- browsing ----------

export interface MovieCard extends MovieRef {
  poster_url: string | null;
  age_rating: string;
  genres: string[];
  rating: number | null;
  reviews: number;
  from_paise: number | null;
}

export interface MovieDetails extends MovieCard {
  description: string;
  trailer_url: string | null;
  credits: Credit[];
}

export interface ShowCategory {
  category: SeatCategory;
  price_paise: number;
  seats: number;
  available: number;
}

export interface ShowTime {
  id: string;
  starts_at: string;
  screen_name: string;
  screen_type: string;
  language: string;
  format: string;
  open: boolean;
  from_paise: number;
  seats: number;
  available: number;
  categories: ShowCategory[];
}

export interface TheatreCard {
  id: string;
  name: string;
  address: string;
  city: string;
  facilities: string[];
  rating: number | null;
  reviews: number;
  distance_km: number;
}

export interface RankedTheatre extends TheatreCard {
  score: number;
  reason: string;
  from_paise: number;
}

type MeasuredFrom = "you" | "city";

export interface NearbyTheatres {
  measured_from: MeasuredFrom;
  items: RankedTheatre[];
}

export interface MovieShows {
  measured_from: MeasuredFrom;
  dates: string[];
  on: string | null;
  theatres: (RankedTheatre & { shows: ShowTime[] })[];
}

export interface TheatreDetails extends TheatreCard {
  city_id: string;
  latitude: number;
  longitude: number;
  screens: string[];
}

export interface TheatreShows {
  dates: string[];
  on: string | null;
  movies: { movie: MovieCard; shows: ShowTime[] }[];
}

export interface ShowPageData extends ShowTime {
  ends_at: string;
  movie: MovieCard;
  theatre_id: string;
  theatre_name: string;
  address: string;
}

export interface Review {
  id: string;
  author: string;
  rating: number;
  comment: string | null;
  created_at: string;
}

export interface MyReview {
  allowed: boolean;
  why_not: string | null;
  rating: number | null;
  comment: string | null;
}

// ---------- suggestions and the chatbot ----------

export interface Preferences {
  genres: string[];
  languages: string[];
  formats: string[];
}

export interface MovieSuggestions {
  based_on: "you" | "city";
  has_preferences: boolean;
  items: (MovieCard & { score: number; reason: string })[];
}

interface ChatShow {
  kind: "show";
  id: string;
  movie_title: string;
  theatre_name: string;
  address: string;
  starts_at: string;
  language: string;
  format: string;
  from_paise: number;
  available: number;
  /** Filled in when the chatbot looked at the show's seats. */
  categories: { category: SeatCategory; price_paise: number; available: number }[];
}

export type ChatCardData = ({ kind: "movie" } & MovieCard) | ({ kind: "theatre" } & TheatreCard) | ChatShow;

export interface ChatAnswer {
  conversation_id: string;
  text: string;
  cards: ChatCardData[];
}

// ---------- choosing seats ----------

/** "Selected" is not here: it exists only in this browser until the seats are held. */
export type SeatState = "AVAILABLE" | "PROCESSING" | "BOOKED";

export interface MapSeat {
  id: string;
  row_label: string;
  number: number;
  row: number;
  column: number;
  category: SeatCategory;
  state: SeatState;
}

export interface SeatMapData {
  show_id: string;
  movie_id: string;
  movie_title: string;
  theatre_name: string;
  screen_name: string;
  screen_type: string;
  language: string;
  format: string;
  starts_at: string;
  open: boolean;
  rows: number;
  columns: number;
  prices: Prices;
  seats: MapSeat[];
  max_seats: number;
  hold_seconds: number;
}

export interface Hold {
  show_id: string;
  seats: { id: string; label: string; category: SeatCategory; price_paise: number }[];
  total_paise: number;
  seconds_left: number;
}

export interface BestSeats {
  seat_ids: string[];
  labels: string[];
  together: boolean;
  reason: string;
  total_paise: number;
}

/** What the live connection sends. Seats missing from "state" are available. */
export type LiveMessage =
  | { type: "state"; seats: Record<string, SeatState> }
  | { type: "changes"; seats: Record<string, SeatState> }
  | { type: "reload" };

// ---------- bookings ----------

export type BookingStatus = "PENDING" | "CONFIRMED" | "EXPIRED" | "CANCELLED";

export interface Booking {
  id: string;
  booking_code: string;
  status: BookingStatus;
  movie_id: string;
  movie_title: string;
  poster_url: string | null;
  age_rating: string;
  language: string;
  format: string;
  theatre_id: string;
  theatre_name: string;
  address: string;
  screen_name: string;
  show_id: string;
  show_status: ShowStatus;
  starts_at: string;
  ends_at: string;
  seats: { label: string; category: SeatCategory; price_paise: number }[];
  ticket_paise: number;
  fee_paise: number;
  tax_paise: number;
  total_paise: number;
  fee_percent: number;
  tax_percent: number;
  created_at: string;
  /** Only for an unpaid booking. */
  seconds_left: number | null;
  can_cancel: boolean;
  cancel_by: string;
  refund_paise: number | null;
  cancelled_at: string | null;
}

// ---------- sales, monitoring and reports ----------

export interface DaySales {
  day: string;
  bookings: number;
  tickets: number;
  revenue_paise: number;
}

export interface NamedSales {
  name: string;
  tickets: number;
  revenue_paise: number;
}

export interface Analytics {
  bookings: number;
  tickets: number;
  revenue_paise: number;
  cancelled: number;
  days: DaySales[];
  movies: NamedSales[];
  theatres: NamedSales[];
  categories: NamedSales[];
}

export interface SoldBooking {
  id: string;
  booking_code: string;
  status: "CONFIRMED" | "CANCELLED";
  customer_name: string;
  movie_title: string;
  theatre_name: string;
  screen_name: string;
  show_id: string;
  starts_at: string;
  seats: string[];
  ticket_paise: number;
  booked_at: string;
}

export interface AdminBooking extends SoldBooking {
  customer_email: string;
  total_paise: number;
}

export interface UpcomingShow {
  id: string;
  movie_title: string;
  theatre_name: string;
  screen_name: string;
  starts_at: string;
  status: ShowStatus;
  seats: number;
  sold: number;
}

export interface AdminShow extends UpcomingShow {
  city: string;
  business_name: string;
}

export interface AdminTheatre {
  id: string;
  name: string;
  city: string;
  business_name: string;
  vendor_id: string;
  is_active: boolean;
  screens: number;
  upcoming_shows: number;
  tickets_sold: number;
}

export interface AdminMovie {
  id: string;
  title: string;
  release_date: string;
  added_by: string | null;
  theatres: number;
  upcoming_shows: number;
  tickets_sold: number;
  rating: number | null;
  reviews: number;
}

export interface Activity {
  id: string;
  action: string;
  by: string;
  target: string;
  reason: string | null;
  at: string;
}

export type IssueStatus = "OPEN" | "IN_PROGRESS" | "RESOLVED";

export interface Issue {
  id: string;
  subject: string;
  description: string;
  status: IssueStatus;
  admin_note: string | null;
  created_at: string;
  updated_at: string;
}

export interface AdminIssue extends Issue {
  reporter_name: string;
  reporter_email: string;
  reporter_role: Role;
}
