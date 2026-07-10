-- ==============================================================================
-- FINDER REALTIME CHAT SYSTEM - DATABASE SCHEMA
-- ==============================================================================

-- 1. Create `conversations` table
CREATE TABLE IF NOT EXISTS public.conversations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    match_id UUID NOT NULL,
    user_one UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    user_two UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT timezone('utc'::text, now()) NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT timezone('utc'::text, now()) NOT NULL,
    UNIQUE(match_id) -- One match = one conversation
);

-- Enable RLS on conversations
ALTER TABLE public.conversations ENABLE ROW LEVEL SECURITY;

-- 2. Create `messages` table
CREATE TABLE IF NOT EXISTS public.messages (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    conversation_id UUID NOT NULL REFERENCES public.conversations(id) ON DELETE CASCADE,
    sender_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    message_type TEXT NOT NULL DEFAULT 'TEXT', -- 'TEXT', 'IMAGE'
    message TEXT,
    image_url TEXT,
    is_read BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT timezone('utc'::text, now()) NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT timezone('utc'::text, now()) NOT NULL
);

-- Enable RLS on messages
ALTER TABLE public.messages ENABLE ROW LEVEL SECURITY;

-- ==============================================================================
-- ROW LEVEL SECURITY (RLS) POLICIES
-- ==============================================================================

-- Conversations: Participants can view their conversations
DO $$ BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_policies WHERE tablename = 'conversations' AND policyname = 'Participants can view conversations'
    ) THEN
        CREATE POLICY "Participants can view conversations"
        ON public.conversations
        FOR SELECT
        USING (auth.uid() = user_one OR auth.uid() = user_two);
    END IF;
END $$;

-- Conversations: Participants can insert conversations (validated safely by backend anyway)
DO $$ BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_policies WHERE tablename = 'conversations' AND policyname = 'Users can insert conversations'
    ) THEN
        CREATE POLICY "Users can insert conversations"
        ON public.conversations
        FOR INSERT
        WITH CHECK (auth.uid() = user_one OR auth.uid() = user_two);
    END IF;
END $$;

-- Messages: Participants can view messages in their conversations
DO $$ BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_policies WHERE tablename = 'messages' AND policyname = 'Participants can view messages'
    ) THEN
        CREATE POLICY "Participants can view messages"
        ON public.messages
        FOR SELECT
        USING (
            EXISTS (
                SELECT 1 FROM public.conversations c
                WHERE c.id = messages.conversation_id
                AND (c.user_one = auth.uid() OR c.user_two = auth.uid())
            )
        );
    END IF;
END $$;

-- Messages: Participants can insert messages to their conversations
DO $$ BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_policies WHERE tablename = 'messages' AND policyname = 'Participants can insert messages'
    ) THEN
        CREATE POLICY "Participants can insert messages"
        ON public.messages
        FOR INSERT
        WITH CHECK (
            auth.uid() = sender_id AND
            EXISTS (
                SELECT 1 FROM public.conversations c
                WHERE c.id = messages.conversation_id
                AND (c.user_one = auth.uid() OR c.user_two = auth.uid())
            )
        );
    END IF;
END $$;

-- Messages: Participants can update messages (e.g. mark as read)
DO $$ BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_policies WHERE tablename = 'messages' AND policyname = 'Participants can update messages'
    ) THEN
        CREATE POLICY "Participants can update messages"
        ON public.messages
        FOR UPDATE
        USING (
            EXISTS (
                SELECT 1 FROM public.conversations c
                WHERE c.id = messages.conversation_id
                AND (c.user_one = auth.uid() OR c.user_two = auth.uid())
            )
        );
    END IF;
END $$;

-- ==============================================================================
-- ENABLE SUPABASE REALTIME
-- ==============================================================================

DO $$ 
BEGIN
    -- Only try to add to publication if publication exists
    IF EXISTS (SELECT 1 FROM pg_publication WHERE pubname = 'supabase_realtime') THEN
        -- Add messages table if not already added
        IF NOT EXISTS (
            SELECT 1 FROM pg_publication_tables 
            WHERE pubname = 'supabase_realtime' AND tablename = 'messages'
        ) THEN
            ALTER PUBLICATION supabase_realtime ADD TABLE public.messages;
        END IF;

        -- Add conversations table if not already added
        IF NOT EXISTS (
            SELECT 1 FROM pg_publication_tables 
            WHERE pubname = 'supabase_realtime' AND tablename = 'conversations'
        ) THEN
            ALTER PUBLICATION supabase_realtime ADD TABLE public.conversations;
        END IF;
    END IF;
END $$;
