export interface User {
  id: number;
  first_name: string;
  last_name: string;
  phone_number: string | null;
  email: string;
  role: string;
  email_verified: boolean;
  twofa_enabled: boolean;
}

export interface GymClass {
  id: number;
  class_name: string;
  instructor_name: string;
  direction_id: number | null;
  start_time: string;
  end_time: string;
  schedule: string;
  capacity: number;
  room: string;
}

export interface Membership {
  id: number;
  name: string;
  description: string | null;
  duration_days: number;
  price: number;
  direction_id: number | null;
  visit_limit: number | null;
  is_active: boolean;
}

export interface Direction {
  id: number;
  name: string;
  description: string | null;
  icon: string | null;
  color: string | null;
  is_active: boolean;
}

export interface Trainer {
  id: number;
  first_name: string;
  last_name: string;
  specialization: string | null;
  bio: string | null;
  photo_url: string | null;
  is_active: boolean;
  user_id: number | null;
}

export interface Promotion {
  id: number;
  name: string;
  description: string | null;
  discount_percent: number | null;
  discount_fixed: number | null;
  promo_type: string;
  valid_from: string | null;
  valid_until: string | null;
  is_active: boolean;
}

export interface AdminClass {
  id: number;
  class_name: string;
  instructor_name: string;
  trainer_id: number | null;
  direction_id: number | null;
  start_time: string;
  end_time: string;
  schedule: string;
  capacity: number;
  room: string;
  is_cancelled: boolean;
}

export interface TrialRequest {
  id: number;
  first_name: string;
  last_name: string | null;
  phone_number: string;
  email: string | null;
  direction_id: number | null;
  desired_date: string | null;
  status: "PENDING" | "CONFIRMED" | "COMPLETED" | "CANCELLED";
  created_at: string;
}

export interface Competition {
  id: number;
  name: string;
  description: string | null;
  event_date: string;
  is_open: boolean;
  direction_id: number | null;
  location: string | null;
  is_active: boolean;
}

export interface ActiveMembership {
  name: string;
  end_date: string;
  user_membership_id: number;
  visit_limit: number | null;
  visits_used: number;
  visits_remaining: number | null;
}

export interface Profile {
  active_memberships: ActiveMembership[];
  booked_classes: GymClass[];
  attended_count: number;
}

export interface Goal {
  id: number;
  title: string;
  exercise: string;
  target_value: number;
  unit: string;
  target_date: string | null;
  status: string;
  current_value: number | null;
}

export interface Notification {
  id: number;
  type: string;
  message: string;
  is_read: boolean;
  created_at: string;
}

export interface Conversation {
  id: number;
  user_id: number;
  subject: string;
  status: string;
  updated_at: string;
  requester_name: string | null;
}

export interface Attachment {
  id: number;
  filename: string;
  content_type: string;
  size: number;
  download_url: string;
}

export interface SupportMessage {
  id: number;
  sender_name: string;
  sender_role: string;
  body: string;
  created_at: string;
  attachments: Attachment[];
}

export interface Review {
  id: number;
  author_name: string | null;
  text: string;
  rating: number | null;
  created_at: string;
}

export interface AdminUser {
  id: number;
  first_name: string;
  last_name: string;
  phone_number: string | null;
  email: string;
  role: string;
  is_blocked: boolean;
  blocked_reason: string | null;
}
