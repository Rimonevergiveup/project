import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:finder/theme/app_theme.dart';
import 'package:finder/shared/post_card.dart';
import 'package:finder/features/post/post_controller.dart';
import 'package:finder/features/search/search_screen.dart';
import 'package:finder/features/post/post_selection_screen.dart';
import 'package:finder/features/chat/messages_screen.dart';
import 'package:finder/features/auth/profile_screen.dart';
import 'package:finder/features/feed/notification_screen.dart';
import 'package:finder/features/feed/home_screen.dart';
import 'package:finder/shared/widgets/floating_nav_bar.dart';

import 'package:finder/shared/widgets/skeleton_loader.dart';
import 'package:finder/shared/document_card.dart';
import 'package:finder/core/localization/app_localizations.dart';

class HomeScreen extends StatefulWidget {
  const HomeScreen({super.key});

  @override
  State<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends State<HomeScreen> with TickerProviderStateMixin {
  int _currentIndex = 0;
  late PageController _pageController;

  final List<Widget> _screens = [
    const HomeFeedContent(),
    const SearchScreen(),
    const MessagesScreen(),
    const ProfileScreen(),
  ];

  @override
  void initState() {
    super.initState();
    _pageController = PageController(initialPage: 0);
  }

  @override
  void dispose() {
    _pageController.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      extendBody: true,
      body: PageView(
        controller: _pageController,
        physics: const NeverScrollableScrollPhysics(),
        children: _screens,
        onPageChanged: (index) {
          setState(() => _currentIndex = index);
        },
      ),
      bottomNavigationBar: FloatingNavBar(
        currentIndex: _currentIndex,
        onTap: (index) {
          final pageIndex = index > 2 ? index - 1 : index;
          _pageController.jumpToPage(pageIndex);
          setState(() => _currentIndex = index);
        },
        onCenterTap: () {
          Navigator.push(
            context,
            PageRouteBuilder(
              pageBuilder: (context, animation, secondaryAnimation) =>
                  const PostSelectionScreen(),
              transitionsBuilder:
                  (context, animation, secondaryAnimation, child) {
                return FadeTransition(
                  opacity: animation,
                  child: SlideTransition(
                    position: Tween<Offset>(
                      begin: const Offset(0, 0.15),
                      end: Offset.zero,
                    ).animate(CurvedAnimation(
                      parent: animation,
                      curve: Curves.easeOutCubic,
                    )),
                    child: child,
                  ),
                );
              },
              transitionDuration: const Duration(milliseconds: 350),
            ),
          );
        },
      ),
    );
  }
}

class HomeFeedContent extends ConsumerStatefulWidget {
  const HomeFeedContent({super.key});

  @override
  ConsumerState<HomeFeedContent> createState() => _HomeFeedContentState();
}

class _HomeFeedContentState extends ConsumerState<HomeFeedContent>
    with SingleTickerProviderStateMixin {
  late TabController _tabController;

  @override
  void initState() {
    super.initState();
    _tabController = TabController(length: 2, vsync: this);
  }

  @override
  void dispose() {
    _tabController.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final postsAsync = ref.watch(postsProvider);
    final selectedFilter = ref.watch(filterProvider);
    final unreadCount = ref.watch(unreadCountProvider);

    return Scaffold(
      body: NestedScrollView(
        headerSliverBuilder: (context, innerBoxIsScrolled) {
          return [
            SliverAppBar(
              floating: true,
              snap: true,
              elevation: 0,
              title: ShaderMask(
                shaderCallback: (bounds) => const LinearGradient(
                  colors: [AppColors.primary, AppColors.accent],
                ).createShader(bounds),
                child: const Text(
                  'FINDER',
                  style: TextStyle(
                    fontWeight: FontWeight.w900,
                    letterSpacing: 2,
                    fontSize: 24,
                  ),
                ),
              ),
              actions: [
                // ONLY NOTIFICATIONS LEFT - AI SEARCH REMOVED
                Padding(
                  padding: const EdgeInsets.only(right: 4),
                  child: IconButton(
                    icon: Stack(
                      children: [
                        const Icon(Icons.notifications_none_rounded),
                        if (unreadCount > 0)
                          Positioned(
                            right: 2,
                            top: 2,
                            child: Container(
                              padding: const EdgeInsets.all(3),
                              decoration: const BoxDecoration(
                                color: AppColors.urgent,
                                shape: BoxShape.circle,
                              ),
                              constraints: const BoxConstraints(
                                  minWidth: 16, minHeight: 16),
                              child: Text(
                                unreadCount > 9 ? '9+' : '$unreadCount',
                                style: const TextStyle(
                                  color: Colors.white,
                                  fontSize: 9,
                                  fontWeight: FontWeight.bold,
                                ),
                                textAlign: TextAlign.center,
                              ),
                            ),
                          ),
                      ],
                    ),
                    onPressed: () {
                      Navigator.push(
                        context,
                        PageRouteBuilder(
                          pageBuilder: (context, animation, _) =>
                              const NotificationScreen(),
                          transitionsBuilder:
                              (context, animation, _, child) {
                            return FadeTransition(
                                opacity: animation, child: child);
                          },
                          transitionDuration:
                              const Duration(milliseconds: 300),
                        ),
                      );
                    },
                  ),
                ),
              ],
            ),
            SliverToBoxAdapter(
              child: Column(
                children: [
                  Padding(
                    padding: const EdgeInsets.symmetric(horizontal: 20),
                    child: Row(
                      children: [
                        Expanded(
                          child: _buildQuickFilter(
                            context,
                            ref,
                            icon: Icons.calendar_today_rounded,
                            label: ref.watch(dateFilterProvider) ?? 'Any Date',
                            onTap: () => _showDateFilterPicker(context, ref),
                            isActive: ref.watch(dateFilterProvider) != null,
                          ),
                        ),
                        const SizedBox(width: 10),
                        Expanded(
                          child: _buildQuickFilter(
                            context,
                            ref,
                            icon: Icons.location_on_rounded,
                            label: ref.watch(locationFilterProvider) ??
                                'Location',
                            onTap: () => _showLocationPicker(context, ref),
                            isActive:
                                ref.watch(locationFilterProvider) != null,
                          ),
                        ),
                      ],
                    ),
                  ),
                  const SizedBox(height: 12),
                  Padding(
                    padding: const EdgeInsets.symmetric(horizontal: 20),
                    child: Row(
                      children: [
                        _buildFilterChip(context, ref, 'All',
                            selectedFilter == 'All'),
                        const SizedBox(width: 8),
                        _buildFilterChip(context, ref, 'Lost',
                            selectedFilter == 'Lost'),
                        const SizedBox(width: 8),
                        _buildFilterChip(context, ref, 'Found',
                            selectedFilter == 'Found'),
                      ],
                    ),
                  ),
                  const SizedBox(height: 12),
                  TabBar(
                    controller: _tabController,
                    tabs: const [
                      Tab(text: 'People'),
                      Tab(text: 'Documents'),
                    ],
                    labelColor: AppColors.primary,
                    unselectedLabelColor: AppColors.textSecondary,
                    indicatorColor: AppColors.primary,
                    indicatorSize: TabBarIndicatorSize.label,
                    dividerColor: Colors.transparent,
                    labelStyle: const TextStyle(
                      fontWeight: FontWeight.bold,
                      fontSize: 15,
                    ),
                    indicatorWeight: 3,
                    indicatorPadding: const EdgeInsets.symmetric(horizontal: 20),
                  ),
                  const SizedBox(height: 8),
                ],
              ),
            ),
          ];
        },
        body: TabBarView(
          controller: _tabController,
          children: [
            _buildPeopleFeed(context, ref, postsAsync),
            _buildDocumentsFeed(context, ref),
          ],
        ),
      ),
    );
  }

  Widget _buildPeopleFeed(
    BuildContext context,
    WidgetRef ref,
    AsyncValue<List<Map<String, dynamic>>> postsAsync,
  ) {
    return postsAsync.when(
      data: (posts) {
        return CustomScrollView(
          slivers: [
            if (posts.isEmpty)
              SliverFillRemaining(
                child: _buildEmptyState(
                  Icons.people_outline_rounded,
                  'No people reported yet',
                  'Be the first to help find someone',
                ),
              )
            else
              SliverPadding(
                padding: const EdgeInsets.fromLTRB(16, 0, 16, 100),
                sliver: SliverList(
                  delegate: SliverChildBuilderDelegate(
                    (context, index) => PostCard(post: posts[index]),
                    childCount: posts.length,
                  ),
                ),
              ),
          ],
        );
      },
      loading: () => SkeletonLoader.list(context: context, itemCount: 3),
      error: (err, stack) => Center(
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            const Icon(Icons.error_outline_rounded,
                size: 48, color: AppColors.error),
            const SizedBox(height: 12),
            Text('Something went wrong',
                style: TextStyle(
                    color: Theme.of(context).textTheme.bodySmall?.color)),
            const SizedBox(height: 8),
            TextButton(
              onPressed: () => ref.invalidate(postsProvider),
              child: const Text('Try Again'),
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildDocumentsFeed(BuildContext context, WidgetRef ref) {
    final docsAsync = ref.watch(documentsProvider);
    return docsAsync.when(
      data: (docs) {
        if (docs.isEmpty) {
          return _buildEmptyState(
            Icons.description_outlined,
            'No documents reported yet',
            'Post found or lost IDs and cards here',
          );
        }
        return CustomScrollView(
          slivers: [
            SliverPadding(
              padding: EdgeInsets.fromLTRB(16, 0, 16, MediaQuery.of(context).viewPadding.bottom + 80),
              sliver: SliverList(
                delegate: SliverChildBuilderDelegate(
                  (context, index) => DocumentCard(doc: docs[index]),
                  childCount: docs.length,
                ),
              ),
            ),
          ],
        );
      },
      loading: () => SkeletonLoader.list(context: context, itemCount: 2),
      error: (err, stack) => Center(child: Text('Error: $err')),
    );
  }

  Widget _buildEmptyState(IconData icon, String title, String subtitle) {
    return Center(
      child: Column(
        mainAxisAlignment: MainAxisAlignment.center,
        children: [
          Container(
            padding: const EdgeInsets.all(24),
            decoration: BoxDecoration(
              color: AppColors.primary.withValues(alpha: 0.06),
              shape: BoxShape.circle,
            ),
            child: Icon(icon, size: 56, color: AppColors.primary.withValues(alpha: 0.4)),
          ),
          const SizedBox(height: 20),
          Text(
            title,
            style: const TextStyle(
              fontSize: 18,
              fontWeight: FontWeight.bold,
              color: AppColors.textPrimary,
            ),
          ),
          const SizedBox(height: 8),
          Text(
            subtitle,
            textAlign: TextAlign.center,
            style: const TextStyle(color: AppColors.textSecondary, fontSize: 14),
          ),
        ],
      ),
    );
  }

  Widget _buildQuickFilter(
    BuildContext context,
    WidgetRef ref, {
    required IconData icon,
    required String label,
    required VoidCallback onTap,
    bool isActive = false,
  }) {
    return Material(
      color: Colors.transparent,
      child: InkWell(
        onTap: onTap,
        borderRadius: BorderRadius.circular(12),
        child: Container(
          padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
          decoration: BoxDecoration(
            color: isActive
                ? AppColors.primary.withValues(alpha: 0.08)
                : Theme.of(context).cardColor,
            borderRadius: BorderRadius.circular(12),
            border: Border.all(
              color: isActive
                  ? AppColors.primary
                  : Theme.of(context).dividerColor.withValues(alpha: 0.5),
            ),
          ),
          child: Row(
            children: [
              Icon(icon, size: 16, color: isActive ? AppColors.primary : AppColors.secondary),
              const SizedBox(width: 8),
              Expanded(
                child: Text(
                  label,
                  style: TextStyle(
                    fontSize: 12,
                    fontWeight: isActive ? FontWeight.w600 : FontWeight.w500,
                    color: isActive ? AppColors.primary : AppColors.textSecondary,
                  ),
                  overflow: TextOverflow.ellipsis,
                ),
              ),
              Icon(
                Icons.keyboard_arrow_down_rounded,
                size: 16,
                color: isActive ? AppColors.primary : AppColors.textTertiary,
              ),
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildFilterChip(
    BuildContext context,
    WidgetRef ref,
    String label,
    bool isSelected,
  ) {
    return Container(
      decoration: BoxDecoration(
        color: isSelected
            ? AppColors.primary
            : Theme.of(context).cardColor,
        borderRadius: BorderRadius.circular(20),
        border: Border.all(
          color: isSelected
              ? AppColors.primary
              : Theme.of(context).dividerColor.withValues(alpha: 0.5),
        ),
        boxShadow: isSelected
            ? [
                BoxShadow(
                  color: AppColors.primary.withValues(alpha: 0.2),
                  blurRadius: 8,
                  offset: const Offset(0, 2),
                ),
              ]
            : null,
      ),
      child: Material(
        color: Colors.transparent,
        child: InkWell(
          onTap: () {
            ref.read(filterProvider.notifier).state = label;
          },
          borderRadius: BorderRadius.circular(20),
          child: Padding(
            padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
            child: Text(
              label,
              style: TextStyle(
                fontSize: 13,
                fontWeight: isSelected ? FontWeight.w700 : FontWeight.w500,
                color: isSelected ? Colors.white : AppColors.textSecondary,
              ),
            ),
          ),
        ),
      ),
    );
  }

  void _showLocationPicker(BuildContext context, WidgetRef ref) {
    final locations = [
      'Dhaka', 'Chittagong', 'Sylhet', 'Rajshahi', 'Khulna',
      'Barisal', 'Rangpur', 'Mymensingh', 'Comilla', 'Gazipur',
    ];

    showModalBottomSheet(
      context: context,
      isScrollControlled: true,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(24)),
      ),
      builder: (context) => SafeArea(
        child: SingleChildScrollView(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Container(
                width: 40,
                height: 4,
                margin: const EdgeInsets.symmetric(vertical: 12),
                decoration: BoxDecoration(
                  color: AppColors.border,
                  borderRadius: BorderRadius.circular(2),
                ),
              ),
              const Padding(
                padding: EdgeInsets.all(16),
                child: Text(
                  'Select Location',
                  style: TextStyle(
                    fontSize: 18,
                    fontWeight: FontWeight.bold,
                  ),
                ),
              ),
              const Divider(height: 1),
              ListTile(
                leading: const Icon(Icons.public),
                title: const Text('All Locations'),
                onTap: () {
                  ref.read(locationFilterProvider.notifier).state = null;
                  Navigator.pop(context);
                },
              ),
              ...locations.map(
                (location) => ListTile(
                  leading: const Icon(Icons.location_on_outlined, size: 20),
                  title: Text(location),
                  onTap: () {
                    ref.read(locationFilterProvider.notifier).state = location;
                    Navigator.pop(context);
                  },
                ),
              ),
              const SizedBox(height: 16),
            ],
          ),
        ),
      ),
    );
  }

  Future<void> _showDateFilterPicker(BuildContext context, WidgetRef ref) async {
    final currentFilter = ref.read(dateFilterProvider);
    DateTime initialDate = DateTime.now();

    if (currentFilter != null) {
      try {
        final parts = currentFilter.split('/');
        if (parts.length == 3) {
          initialDate = DateTime(
            int.parse(parts[2]),
            int.parse(parts[0]),
            int.parse(parts[1]),
          );
        }
      } catch (_) {}
    }

    showModalBottomSheet(
      context: context,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(24)),
      ),
      builder: (context) => SafeArea(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Container(
              width: 40,
              height: 4,
              margin: const EdgeInsets.symmetric(vertical: 12),
              decoration: BoxDecoration(
                color: AppColors.border,
                borderRadius: BorderRadius.circular(2),
              ),
            ),
            const Padding(
              padding: EdgeInsets.all(16),
              child: Text(
                'Filter by Date',
                style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold),
              ),
            ),
            const Divider(height: 1),
            ListTile(
              leading: const Icon(Icons.calendar_today_rounded),
              title: const Text('Pick a Date'),
              trailing: const Icon(Icons.chevron_right_rounded),
              onTap: () async {
                Navigator.pop(context);
                final picked = await showDatePicker(
                  context: context,
                  initialDate: initialDate,
                  firstDate: DateTime(2000),
                  lastDate: DateTime.now(),
                  builder: (context, child) {
                    return Theme(
                      data: Theme.of(context).copyWith(
                        colorScheme: Theme.of(context).colorScheme.copyWith(
                          primary: AppColors.primary,
                        ),
                      ),
                      child: child!,
                    );
                  },
                );
                if (picked != null) {
                  final formattedDate =
                      "${picked.month.toString().padLeft(2, '0')}/${picked.day.toString().padLeft(2, '0')}/${picked.year}";
                  ref.read(dateFilterProvider.notifier).state = formattedDate;
                }
              },
            ),
            if (currentFilter != null)
              ListTile(
                leading: const Icon(Icons.clear_rounded, color: AppColors.error),
                title: const Text('Clear Filter',
                    style: TextStyle(color: AppColors.error)),
                onTap: () {
                  ref.read(dateFilterProvider.notifier).state = null;
                  Navigator.pop(context);
                },
              ),
            const SizedBox(height: 16),
          ],
        ),
      ),
    );
  }
}