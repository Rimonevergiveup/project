import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:supabase_flutter/supabase_flutter.dart'; // Added this import
import 'package:finder/theme/app_theme.dart';
import 'package:finder/theme/theme_controller.dart';
import 'package:finder/features/auth/auth_controller.dart';
import 'package:finder/features/auth/profile_edit_screen.dart';
import 'package:finder/features/auth/user_posts_screen.dart';
import 'package:finder/core/localization/app_localizations.dart';
import 'package:finder/core/localization/locale_controller.dart';
import 'package:cached_network_image/cached_network_image.dart';

// FIX: Created a new provider that counts BOTH People posts AND Documents
final userCombinedStatsProvider = FutureProvider<Map<String, int>>((ref) async {
  final user = ref.watch(authControllerProvider).value;
  if (user == null) return {'total': 0, 'found': 0, 'lost': 0};

  final supabase = Supabase.instance.client;

  try {
    // Fetch person posts count (deleted_at needed to exclude soft-deleted)
    final postsRaw = await supabase
        .from('posts')
        .select('type, deleted_at')
        .eq('authorId', user.id);

    // Fetch documents count
    final docsRaw = await supabase
        .from('documents')
        .select('type, deleted_at')
        .eq('authorId', user.id);

    // Exclude soft-deleted records from statistics.
    final postsData =
        List<Map<String, dynamic>>.from(postsRaw).where((p) => p['deleted_at'] == null).toList();
    final docsData =
        List<Map<String, dynamic>>.from(docsRaw).where((d) => d['deleted_at'] == null).toList();

    // Calculate combined stats
    int total = postsData.length + docsData.length;
    int found = postsData.where((p) => p['type'] == 'found').length +
                docsData.where((d) => d['type'] == 'found').length;
    int lost = postsData.where((p) => p['type'] == 'lost').length +
               docsData.where((d) => d['type'] == 'lost').length;

    return {'total': total, 'found': found, 'lost': lost};
  } catch (e) {
    debugPrint('Error fetching stats: $e');
    return {'total': 0, 'found': 0, 'lost': 0};
  }
});

class ProfileScreen extends ConsumerWidget {
  const ProfileScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final userDataAsync = ref.watch(userDataProvider);
    final postStatsAsync = ref.watch(userCombinedStatsProvider); // FIX: Changed to use the new combined provider
    final themeMode = ref.watch(themeProvider);

    return Scaffold(
      body: userDataAsync.when(
        data: (userData) {
          if (userData == null) {
            return Center(
              child: Column(
                mainAxisAlignment: MainAxisAlignment.center,
                children: [
                  const Icon(Icons.error_outline, size: 64, color: AppColors.error),
                  const SizedBox(height: 16),
                  Text(AppLocalizations.of(context)!.translate('user_not_found')),
                  const SizedBox(height: 24),
                  ElevatedButton(
                    onPressed: () => ref.read(authControllerProvider.notifier).signOut(),
                    child: const Text('Logout'),
                  ),
                ],
              ),
            );
          }

          final name = userData['fullName'] ?? AppLocalizations.of(context)!.translate('unknown');
          final email = userData['email'] ?? '';
          final phone = userData['phoneNumber'] ?? '';
          final district = userData['district'] ?? '';
          final initials = name.isNotEmpty
              ? name.substring(0, name.contains(' ') ? 2 : 1).toUpperCase()
              : '??';

          return CustomScrollView(
            slivers: [
              SliverAppBar(
                expandedHeight: 280,
                pinned: true,
                stretch: true,
                flexibleSpace: FlexibleSpaceBar(
                  stretchModes: const [StretchMode.zoomBackground],
                  background: Stack(
                    fit: StackFit.expand,
                    children: [
                      Container(
                        decoration: const BoxDecoration(
                          gradient: LinearGradient(
                            begin: Alignment.topLeft,
                            end: Alignment.bottomRight,
                            colors: [AppColors.primary, Color(0xFF6366F1)],
                          ),
                        ),
                      ),
                      Positioned(
                        bottom: 0,
                        left: 0,
                        right: 0,
                        child: Container(
                          height: 100,
                          decoration: BoxDecoration(
                            gradient: LinearGradient(
                              begin: Alignment.bottomCenter,
                              end: Alignment.topCenter,
                              colors: [
                                Theme.of(context).scaffoldBackgroundColor,
                                Theme.of(context).scaffoldBackgroundColor.withValues(alpha: 0),
                              ],
                            ),
                          ),
                        ),
                      ),
                      Column(
                        mainAxisAlignment: MainAxisAlignment.center,
                        children: [
                          Container(
                            padding: const EdgeInsets.all(4),
                            decoration: const BoxDecoration(
                              color: Colors.white,
                              shape: BoxShape.circle,
                              boxShadow: [
                                BoxShadow(
                                  color: Colors.black26,
                                  blurRadius: 10,
                                  offset: Offset(0, 5),
                                ),
                              ],
                            ),
                            child: userData['profileImageUrl'] != null
                                ? CircleAvatar(
                                    radius: 50,
                                    backgroundImage: CachedNetworkImageProvider(
                                      userData['profileImageUrl'],
                                    ),
                                  )
                                : CircleAvatar(
                                    radius: 50,
                                    backgroundColor: AppColors.primary,
                                    child: Text(
                                      initials,
                                      style: const TextStyle(
                                        color: Colors.white,
                                        fontSize: 32,
                                        fontWeight: FontWeight.bold,
                                      ),
                                    ),
                                  ),
                          ),
                          const SizedBox(height: 16),
                          Text(
                            name,
                            style: const TextStyle(
                              color: Colors.white,
                              fontSize: 24,
                              fontWeight: FontWeight.bold,
                              shadows: [
                                Shadow(
                                  color: Colors.black26,
                                  blurRadius: 4,
                                  offset: Offset(0, 2),
                                ),
                              ],
                            ),
                          ),
                          Text(
                            email,
                            style: TextStyle(
                              color: Colors.white.withValues(alpha: 0.8),
                              fontSize: 14,
                            ),
                          ),
                        ],
                      ),
                    ],
                  ),
                ),
                actions: [
                  IconButton(
                    icon: Icon(
                      themeMode == ThemeMode.light ? Icons.dark_mode : Icons.light_mode,
                      color: Colors.white,
                    ),
                    onPressed: () => ref.read(themeProvider.notifier).toggleTheme(),
                  ),
                  IconButton(
                    icon: const Icon(Icons.language, color: Colors.white),
                    onPressed: () => ref.read(localeControllerProvider.notifier).toggleLocale(),
                  ),
                ],
              ),
              SliverToBoxAdapter(
                child: Padding(
                  padding: EdgeInsets.fromLTRB(16, 0, 16, MediaQuery.of(context).viewPadding.bottom + 80), // Added bottom padding for floating nav bar
                  child: Column(
                    children: [
                      // Stats Row
                      postStatsAsync.when(
                        data: (stats) => Container(
                          padding: const EdgeInsets.all(20),
                          decoration: BoxDecoration(
                            color: Theme.of(context).cardColor,
                            borderRadius: BorderRadius.circular(20),
                            boxShadow: [
                              BoxShadow(
                                color: Colors.black.withValues(alpha: 0.05),
                                blurRadius: 10,
                                spreadRadius: 1,
                              ),
                            ],
                          ),
                          child: Row(
                            mainAxisAlignment: MainAxisAlignment.spaceEvenly,
                            children: [
                              _buildStatItem(context, stats['total'].toString(), 'Posts'),
                              _getDivider(context),
                              _buildStatItem(context, stats['found'].toString(), 'Found'),
                              _getDivider(context),
                              _buildStatItem(context, stats['lost'].toString(), 'Lost'),
                            ],
                          ),
                        ),
                        loading: () => const Center(child: LinearProgressIndicator()),
                        error: (err, _) => const Text('Stats Error'),
                      ),
                      const SizedBox(height: 30),
                      
                      // Contact Section
                      _buildSectionHeader(context, AppLocalizations.of(context)!.translate('contact_info'), onAction: () {
                        Navigator.push(
                          context,
                          MaterialPageRoute(
                            builder: (context) => ProfileEditScreen(userData: userData),
                          ),
                        );
                      }),
                      const SizedBox(height: 12),
                      _buildPremiumTile(
                        context,
                        icon: Icons.phone_android_rounded,
                        title: phone,
                        subtitle: 'Mobile Number',
                      ),
                      _buildPremiumTile(
                        context,
                        icon: Icons.location_on_rounded,
                        title: '$district, Bangladesh',
                        subtitle: 'Location',
                      ),
                      
                      const SizedBox(height: 30),
                      
                      // Posts Section
                      _buildSectionHeader(context, AppLocalizations.of(context)!.translate('my_posts')),
                      const SizedBox(height: 12),
                      _buildPremiumClickableTile(
                        context,
                        icon: Icons.grid_view_rounded,
                        title: 'All Posts',
                        onTap: () => Navigator.push(context, MaterialPageRoute(builder: (context) => const UserPostsScreen(title: 'All Posts'))),
                      ),
                      _buildPremiumClickableTile(
                        context,
                        icon: Icons.search_off_rounded,
                        title: 'Lost Cases',
                        onTap: () => Navigator.push(context, MaterialPageRoute(builder: (context) => const UserPostsScreen(typeFilter: 'lost', title: 'Lost Cases'))),
                      ),
                      _buildPremiumClickableTile(
                        context,
                        icon: Icons.check_circle_rounded,
                        title: 'Found Cases',
                        onTap: () => Navigator.push(context, MaterialPageRoute(builder: (context) => const UserPostsScreen(typeFilter: 'found', title: 'Found Cases'))),
                      ),
                      
                      const SizedBox(height: 40),
                      SizedBox(
                        width: double.infinity,
                        height: 56,
                        child: TextButton.icon(
                          onPressed: () => ref.read(authControllerProvider.notifier).signOut(),
                          icon: const Icon(Icons.logout_rounded, color: AppColors.error),
                          label: Text(
                            AppLocalizations.of(context)!.translate('logout'),
                            style: const TextStyle(color: AppColors.error, fontWeight: FontWeight.bold),
                          ),
                          style: TextButton.styleFrom(
                            backgroundColor: AppColors.error.withValues(alpha: 0.1),
                            shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16)),
                          ),
                        ),
                      ),
                      const SizedBox(height: 40),
                    ],
                  ),
                ),
              ),
            ],
          );
        },
        loading: () => const Center(child: CircularProgressIndicator()),
        error: (err, stack) => Center(
          child: Column(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              const Icon(Icons.error_outline, size: 48, color: AppColors.error),
              const SizedBox(height: 16),
              Text('Error loading profile: $err'),
              TextButton(onPressed: () => ref.invalidate(userDataProvider), child: const Text('Retry')),
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildStatItem(BuildContext context, String value, String label) {
    return Column(
      children: [
        Text(
          value,
          style: const TextStyle(
            fontSize: 20,
            fontWeight: FontWeight.bold,
            color: AppColors.primary,
          ),
        ),
        Text(
          label,
          style: TextStyle(
            fontSize: 12,
            color: Theme.of(context).textTheme.bodySmall?.color?.withValues(alpha: 0.6),
          ),
        ),
      ],
    );
  }

  Widget _getDivider(BuildContext context) {
    return Container(
      height: 30,
      width: 1,
      color: Theme.of(context).dividerColor,
    );
  }

  Widget _buildSectionHeader(BuildContext context, String title, {VoidCallback? onAction}) {
    return Row(
      mainAxisAlignment: MainAxisAlignment.spaceBetween,
      children: [
        Text(
          title,
          style: const TextStyle(fontSize: 18, fontWeight: FontWeight.bold),
        ),
        if (onAction != null)
          TextButton(
            onPressed: onAction,
            child: const Text('Edit'),
          ),
      ],
    );
  }

  Widget _buildPremiumTile(BuildContext context, {required IconData icon, required String title, required String subtitle}) {
    return Container(
      margin: const EdgeInsets.only(bottom: 12),
      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
      decoration: BoxDecoration(
        color: Theme.of(context).cardColor,
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: Theme.of(context).dividerColor.withValues(alpha: 0.5)),
      ),
      child: Row(
        children: [
          Container(
            padding: const EdgeInsets.all(8),
            decoration: BoxDecoration(
              color: AppColors.primary.withValues(alpha: 0.1),
              borderRadius: BorderRadius.circular(10),
            ),
            child: Icon(icon, color: AppColors.primary, size: 20),
          ),
          const SizedBox(width: 16),
          Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                title,
                style: const TextStyle(fontWeight: FontWeight.w600, fontSize: 15),
              ),
              Text(
                subtitle,
                style: TextStyle(
                  fontSize: 12,
                  color: Theme.of(context).textTheme.bodySmall?.color?.withValues(alpha: 0.6),
                ),
              ),
            ],
          ),
        ],
      ),
    );
  }

  Widget _buildPremiumClickableTile(BuildContext context, {required IconData icon, required String title, required VoidCallback onTap}) {
    return InkWell(
      onTap: onTap,
      borderRadius: BorderRadius.circular(16),
      child: Container(
        margin: const EdgeInsets.only(bottom: 12),
        padding: const EdgeInsets.all(16),
        decoration: BoxDecoration(
          color: Theme.of(context).cardColor,
          borderRadius: BorderRadius.circular(16),
          boxShadow: [
            BoxShadow(
              color: Colors.black.withValues(alpha: 0.02),
              blurRadius: 5,
              offset: const Offset(0, 2),
            ),
          ],
        ),
        child: Row(
          children: [
            Icon(icon, color: AppColors.secondary, size: 24),
            const SizedBox(width: 16),
            Text(
              title,
              style: const TextStyle(fontWeight: FontWeight.w500, fontSize: 16),
            ),
            const Spacer(),
            Icon(Icons.chevron_right_rounded, color: Theme.of(context).hintColor),
          ],
        ),
      ),
    );
  }
}