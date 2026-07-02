import { createClient } from '@supabase/supabase-js'

const SUPABASE_URL = 'https://iiapdvqsmwsvytlzqmav.supabase.co'
const SUPABASE_ANON_KEY = 'eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6ImlpYXBkdnFzbXdzdnl0bHpxbWF2Iiwicm9sZSI6ImFub24iLCJpYXQiOjE3ODI5NjQyNTUsImV4cCI6MjA5ODU0MDI1NX0.xi42n5qCmJiG1X8XC4v7Snzq-DhE1U7MM2-Gs0IJi9I'

export const supabase = createClient(SUPABASE_URL, SUPABASE_ANON_KEY)
