export type Role = "user" | "assistant";

export interface User {
  id: number;
  username: string;
  email: string;
}

export interface Conversation {
  id: number;
  title: string;
  created_at: string;
  updated_at: string;
}

export interface Message {
  id: number;
  role: Role;
  content: string;
  truncated: boolean;
  created_at: string;
}
