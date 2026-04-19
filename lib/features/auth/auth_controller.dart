import 'package:supabase_flutter/supabase_flutter.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

final supabaseProvider = Provider<SupabaseClient>(
  (ref) => Supabase.instance.client,
);

final authControllerProvider =
    StateNotifierProvider<AuthController, AsyncValue<User?>>((ref) {
      return AuthController(supabase: ref.watch(supabaseProvider));
    });

final userDataProvider = FutureProvider<Map<String, dynamic>?>((ref) async {
  final user = ref.watch(authControllerProvider).value;
  if (user == null) return null;

  final response = await ref
      .read(supabaseProvider)
      .from('users')
      .select()
      .eq('uid', user.id)
      .maybeSingle();
  return response;
});

// Provider for user's post counts
final userPostStatsProvider = FutureProvider<Map<String, int>>((ref) async {
  final user = ref.watch(authControllerProvider).value;
  if (user == null) return {'total': 0, 'lost': 0, 'found': 0};

  final posts = await ref
      .read(supabaseProvider)
      .from('posts')
      .select('type')
      .eq('authorId', user.id);

  final total = posts.length;
  final lost = posts.where((p) => p['type'] == 'lost').length;
  final found = posts.where((p) => p['type'] == 'found').length;
  return {'total': total, 'lost': lost, 'found': found};
});

class AuthController extends StateNotifier<AsyncValue<User?>> {
  final SupabaseClient _supabase;

  AuthController({required SupabaseClient supabase})
    : _supabase = supabase,
      super(AsyncValue.data(supabase.auth.currentUser)) {
    _supabase.auth.onAuthStateChange.listen((data) {
      state = AsyncValue.data(data.session?.user);
    });
  }

  // Clear error state
  void clearError() {
    if (state.hasError) {
      state = AsyncValue.data(_supabase.auth.currentUser);
    }
  }

  Future<void> signUp({
    required String email,
    required String password,
    required String fullName,
    required String phoneNumber,
    required String district,
  }) async {
    state = const AsyncValue.loading();
    try {
      final response = await _supabase.auth.signUp(
        email: email,
        password: password,
      );

      if (response.user != null) {
        await _supabase.from('users').insert({
          'id': response.user!.id,
          'uid': response.user!.id,
          'email': email,
          'fullName': fullName,
          'phoneNumber': phoneNumber,
          'district': district,
          'createdAt': DateTime.now().toIso8601String(),
        });
      }
      state = AsyncValue.data(response.user);
    } catch (e, stack) {
      state = AsyncValue.error(e, stack);
      // Auto-clear error after 3 seconds to prevent cascade
      Future.delayed(const Duration(seconds: 3), () {
        if (state.hasError) {
          state = AsyncValue.data(_supabase.auth.currentUser);
        }
      });
    }
  }

  Future<void> signIn({required String email, required String password}) async {
    state = const AsyncValue.loading();
    try {
      final response = await _supabase.auth.signInWithPassword(
        email: email,
        password: password,
      );
      state = AsyncValue.data(response.user);
    } catch (e, stack) {
      state = AsyncValue.error(e, stack);
      // Auto-clear error after 3 seconds to prevent cascade
      Future.delayed(const Duration(seconds: 3), () {
        if (state.hasError) {
          state = AsyncValue.data(_supabase.auth.currentUser);
        }
      });
    }
  }

  Future<void> signOut() async {
    await _supabase.auth.signOut();
  }
}
