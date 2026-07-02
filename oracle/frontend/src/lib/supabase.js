import { createClient } from '@supabase/supabase-js'

const SUPABASE_URL = 'https://iiapdvqsmsvytlzqmav.supabase.co'
const SUPABASE_ANON_KEY = 'sb_publishable__PS8Tr2WVsXrMeDoKlhjRQ_9j9RlT41'

export const supabase = createClient(SUPABASE_URL, SUPABASE_ANON_KEY)
