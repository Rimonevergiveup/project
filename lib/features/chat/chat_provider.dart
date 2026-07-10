import 'dart:async';
import 'dart:math';

import 'package:flutter/foundation.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:supabase_flutter/supabase_flutter.dart';
import 'package:finder/features/chat/chat_repository.dart';

final chatRepoProvider = Provider<ChatRepository>((ref) => ChatRepository());

// ============================================================================
// CONVERSATIONS LIST PROVIDER
// ============================================================================

class ChatListState {
  final List<Map<String, dynamic>> conversations;
  final int unreadCount;

  ChatListState({required this.conversations, required this.unreadCount});

  ChatListState copyWith({List<Map<String, dynamic>>? conversations, int? unreadCount}) {
    return ChatListState(
      conversations: conversations ?? this.conversations,
      unreadCount: unreadCount ?? this.unreadCount,
    );
  }
}

class ChatListNotifier extends AsyncNotifier<ChatListState> {
  RealtimeChannel? _channel;
  Timer? _reconnectTimer;
  int _reconnectAttempts = 0;
  final _maxReconnectDelay = 30000;

  @override
  Future<ChatListState> build() async {
    ref.onDispose(() => _cleanupRealtime());
    _setupRealtime();
    return _fetchData();
  }

  Future<ChatListState> _fetchData() async {
    final repo = ref.read(chatRepoProvider);
    final convs = await repo.getConversations();
    final count = await repo.getUnreadCount();
    return ChatListState(conversations: convs, unreadCount: count);
  }

  void _setupRealtime() {
    _cleanupRealtime();
    try {
      final supabase = Supabase.instance.client;
      final userId = supabase.auth.currentUser?.id;
      if (userId == null) return;

      _channel = supabase.channel('public:conversations_list');
      
      // Listen to both conversations and messages to update the list view
      _channel!.onPostgresChanges(
        event: PostgresChangeEvent.all,
        schema: 'public',
        table: 'conversations',
        callback: (_) => refresh(),
      ).onPostgresChanges(
        event: PostgresChangeEvent.all,
        schema: 'public',
        table: 'messages',
        callback: (_) => refresh(),
      ).subscribe((status, [error]) {
        if (status == RealtimeSubscribeStatus.closed || status == RealtimeSubscribeStatus.channelError) {
          _scheduleReconnect();
        } else if (status == RealtimeSubscribeStatus.subscribed) {
          _reconnectAttempts = 0;
        }
      });
    } catch (e) {
      _scheduleReconnect();
    }
  }

  void _scheduleReconnect() {
    _reconnectTimer?.cancel();
    final delay = min(1000 * pow(2, _reconnectAttempts).toInt(), _maxReconnectDelay);
    _reconnectAttempts++;
    _reconnectTimer = Timer(Duration(milliseconds: delay), _setupRealtime);
  }

  void _cleanupRealtime() {
    _reconnectTimer?.cancel();
    if (_channel != null) {
      Supabase.instance.client.removeChannel(_channel!);
      _channel = null;
    }
  }

  Future<void> refresh() async {
    try {
      final newState = await _fetchData();
      state = AsyncValue.data(newState);
    } catch (e, st) {
      if (!state.hasValue) {
        state = AsyncValue.error(e, st);
      }
    }
  }
}

final chatListProvider = AsyncNotifierProvider<ChatListNotifier, ChatListState>(() {
  return ChatListNotifier();
});

// ============================================================================
// ACTIVE CHAT PROVIDER
// ============================================================================

class ActiveChatState {
  final String conversationId;
  final List<Map<String, dynamic>> messages;
  final bool hasMore;

  ActiveChatState({required this.conversationId, required this.messages, required this.hasMore});

  ActiveChatState copyWith({List<Map<String, dynamic>>? messages, bool? hasMore}) {
    return ActiveChatState(
      conversationId: conversationId,
      messages: messages ?? this.messages,
      hasMore: hasMore ?? this.hasMore,
    );
  }
}

class ActiveChatNotifier extends FamilyAsyncNotifier<ActiveChatState, String> {
  RealtimeChannel? _channel;
  Timer? _reconnectTimer;
  int _reconnectAttempts = 0;
  final _maxReconnectDelay = 30000;

  @override
  Future<ActiveChatState> build(String arg) async {
    ref.onDispose(() => _cleanupRealtime());
    _setupRealtime(arg);
    return _fetchMessages(arg, 0);
  }

  Future<ActiveChatState> _fetchMessages(String conversationId, int offset) async {
    final repo = ref.read(chatRepoProvider);
    final data = await repo.getMessages(conversationId, offset: offset);
    
    // Mark as read when fetching
    repo.markAsRead(conversationId).catchError((_) {});

    return ActiveChatState(
      conversationId: conversationId,
      messages: List<Map<String, dynamic>>.from(data['messages']),
      hasMore: data['has_more'] as bool,
    );
  }

  Future<void> loadMore() async {
    if (state.isLoading || state.hasError) return;
    final currentState = state.value!;
    if (!currentState.hasMore) return;

    try {
      final data = await ref.read(chatRepoProvider).getMessages(
        currentState.conversationId, 
        offset: currentState.messages.length
      );
      
      final newMessages = List<Map<String, dynamic>>.from(data['messages']);
      state = AsyncValue.data(currentState.copyWith(
        messages: [...currentState.messages, ...newMessages],
        hasMore: data['has_more'] as bool,
      ));
    } catch (e) {
      debugPrint('Error loading more messages: $e');
    }
  }

  Future<void> sendMessage(String text) async {
    final currentState = state.value;
    if (currentState == null) return;
    final convId = currentState.conversationId;

    // Optimistic UI update
    final tempId = DateTime.now().millisecondsSinceEpoch.toString();
    final tempMsg = {
      'id': tempId,
      'conversation_id': convId,
      'sender_id': Supabase.instance.client.auth.currentUser!.id,
      'message_type': 'TEXT',
      'message': text,
      'is_read': false,
      'created_at': DateTime.now().toIso8601String(),
    };
    
    state = AsyncValue.data(currentState.copyWith(
      messages: [tempMsg, ...currentState.messages],
    ));

    try {
      final realMsg = await ref.read(chatRepoProvider).sendMessage(convId, message: text);
      // Replace temp message with real one
      final msgs = List<Map<String, dynamic>>.from(state.value!.messages);
      final idx = msgs.indexWhere((m) => m['id'] == tempId);
      if (idx != -1) {
        msgs[idx] = realMsg;
        state = AsyncValue.data(state.value!.copyWith(messages: msgs));
      }
    } catch (e) {
      // Revert temp message on failure
      final msgs = List<Map<String, dynamic>>.from(state.value!.messages);
      msgs.removeWhere((m) => m['id'] == tempId);
      state = AsyncValue.data(state.value!.copyWith(messages: msgs));
      debugPrint('Failed to send message: $e');
      rethrow;
    }
  }

  void _setupRealtime(String conversationId) {
    _cleanupRealtime();
    try {
      final supabase = Supabase.instance.client;
      _channel = supabase.channel('public:messages:$conversationId');
      
      _channel!.onPostgresChanges(
        event: PostgresChangeEvent.insert,
        schema: 'public',
        table: 'messages',
        filter: PostgresChangeFilter(
          type: PostgresChangeFilterType.eq,
          column: 'conversation_id',
          value: conversationId,
        ),
        callback: (payload) {
          final newMsg = payload.newRecord;
          if (newMsg['sender_id'] != supabase.auth.currentUser?.id) {
            _handleIncomingMessage(newMsg);
          }
        },
      ).onPostgresChanges(
        event: PostgresChangeEvent.update,
        schema: 'public',
        table: 'messages',
        filter: PostgresChangeFilter(
          type: PostgresChangeFilterType.eq,
          column: 'conversation_id',
          value: conversationId,
        ),
        callback: (payload) {
           _handleMessageUpdated(payload.newRecord);
        }
      ).subscribe((status, [error]) {
        if (status == RealtimeSubscribeStatus.closed || status == RealtimeSubscribeStatus.channelError) {
          _scheduleReconnect(conversationId);
        } else if (status == RealtimeSubscribeStatus.subscribed) {
          _reconnectAttempts = 0;
        }
      });
    } catch (e) {
      _scheduleReconnect(conversationId);
    }
  }
  
  void _handleIncomingMessage(Map<String, dynamic> msg) {
    if (state.value == null) return;
    final msgs = List<Map<String, dynamic>>.from(state.value!.messages);
    if (!msgs.any((m) => m['id'] == msg['id'])) {
      msgs.insert(0, msg);
      state = AsyncValue.data(state.value!.copyWith(messages: msgs));
      
      // Mark as read since we are actively looking at the chat
      ref.read(chatRepoProvider).markAsRead(state.value!.conversationId).catchError((_) {});
    }
  }

  void _handleMessageUpdated(Map<String, dynamic> msg) {
    if (state.value == null) return;
    final msgs = List<Map<String, dynamic>>.from(state.value!.messages);
    final idx = msgs.indexWhere((m) => m['id'] == msg['id']);
    if (idx != -1) {
      msgs[idx] = msg;
      state = AsyncValue.data(state.value!.copyWith(messages: msgs));
    }
  }

  void _scheduleReconnect(String conversationId) {
    _reconnectTimer?.cancel();
    final delay = min(1000 * pow(2, _reconnectAttempts).toInt(), _maxReconnectDelay);
    _reconnectAttempts++;
    _reconnectTimer = Timer(Duration(milliseconds: delay), () => _setupRealtime(conversationId));
  }

  void _cleanupRealtime() {
    _reconnectTimer?.cancel();
    if (_channel != null) {
      Supabase.instance.client.removeChannel(_channel!);
      _channel = null;
    }
  }
}

final activeChatProvider = AsyncNotifierProviderFamily<ActiveChatNotifier, ActiveChatState, String>(() {
  return ActiveChatNotifier();
});
