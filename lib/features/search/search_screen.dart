import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:finder/theme/app_theme.dart';
import 'package:finder/shared/post_card.dart';
import 'package:finder/shared/document_card.dart';
import 'package:finder/core/localization/app_localizations.dart';
import 'package:supabase_flutter/supabase_flutter.dart';

class SearchScreen extends ConsumerStatefulWidget {
  const SearchScreen({super.key});

  @override
  ConsumerState<SearchScreen> createState() => _SearchScreenState();
}

class _SearchScreenState extends ConsumerState<SearchScreen> {
  final TextEditingController _searchController = TextEditingController();
  String _activeCategory = 'All'; // All, People, Documents
  String _activeStatus = 'All';   // All, Lost, Found
  String _searchQuery = '';
  String? _selectedLocation;
  
  List<Map<String, dynamic>> _searchResults = [];
  bool _isLoading = false;

  @override
  void initState() {
    super.initState();
    _fetchResults();
  }

  Future<void> _fetchResults() async {
    setState(() => _isLoading = true);
    final supabase = Supabase.instance.client;

    try {
      List<Map<String, dynamic>> combinedResults = [];

      // Sanitize the free-text search input before it is interpolated into a
      // PostgREST ``.or(...)`` filter. Without this, characters like ``,`` and
      // ``)`` would let a crafted query smuggle additional filter clauses.
      // We escape the LIKE wildcards ``%``/``_`` too so a literal ``%`` typed
      // by the user matches a literal ``%`` instead of "anything".
      final String safeQuery = _sanitizeForOrFilter(_searchQuery);

      // 1. Fetch from Posts (People) if category is All or People
      if (_activeCategory == 'All' || _activeCategory == 'People') {
        dynamic postQuery = supabase.from('posts').select();

        if (_activeStatus != 'All') {
          postQuery = postQuery.eq('type', _activeStatus.toLowerCase());
        }

        if (_selectedLocation != null) {
          postQuery = postQuery.ilike('location', '%$_selectedLocation%');
        }

        if (safeQuery.isNotEmpty) {
          postQuery = postQuery.or('name.ilike.%$safeQuery%,description.ilike.%$safeQuery%,location.ilike.%$safeQuery%');
        }

        // Cap the result set — an unbounded select would fetch every row.
        final postData =
            await postQuery.order('createdAt', ascending: false).limit(100);
        final postsWithId = List<Map<String, dynamic>>.from(postData)
            // Hide soft-deleted reports (deleted_at is set on soft delete).
            .where((p) => p['deleted_at'] == null)
            .map((p) {
          p['postId'] = p['id'];
          p['_itemType'] = 'person';
          return p;
        }).toList();
        combinedResults.addAll(postsWithId);
      }

      // 2. Fetch from Documents if category is All or Documents
      if (_activeCategory == 'All' || _activeCategory == 'Documents') {
        dynamic docQuery = supabase.from('documents').select();

        if (_activeStatus != 'All') {
          docQuery = docQuery.eq('type', _activeStatus.toLowerCase());
        }

        if (_selectedLocation != null) {
          docQuery = docQuery.ilike('location', '%$_selectedLocation%');
        }

        if (safeQuery.isNotEmpty) {
          docQuery = docQuery.or('owner_name.ilike.%$safeQuery%,doc_type.ilike.%$safeQuery%,description.ilike.%$safeQuery%');
        }

        // Cap the result set — an unbounded select would fetch every row.
        final docData =
            await docQuery.order('createdAt', ascending: false).limit(100);
        final docsWithId = List<Map<String, dynamic>>.from(docData)
            // Hide soft-deleted documents.
            .where((d) => d['deleted_at'] == null)
            .map((d) {
          d['_itemType'] = 'document';
          return d;
        }).toList();
        combinedResults.addAll(docsWithId);
      }



      // Sort by createdAt
      combinedResults.sort((a, b) {
        final dateA = DateTime.tryParse(a['createdAt'] ?? '') ?? DateTime(2000);
        final dateB = DateTime.tryParse(b['createdAt'] ?? '') ?? DateTime(2000);
        return dateB.compareTo(dateA);
      });

      setState(() {
        _searchResults = combinedResults;
      });
    } catch (e) {
      debugPrint('Search failed: $e');
    } finally {
      setState(() => _isLoading = false);
    }
  }

  /// Escape characters that have meaning inside a PostgREST ``.or(...)``
  /// filter or in an ``ilike`` pattern. Returns an empty string if the input
  /// is empty. This is not a full parser — it removes the specific characters
  /// that would let a caller smuggle in extra filter clauses.
  String _sanitizeForOrFilter(String raw) {
    final String trimmed = raw.trim();
    if (trimmed.isEmpty) return '';
    return trimmed
        .replaceAll('\\', r'\\')
        .replaceAll(',', ' ')
        .replaceAll('(', ' ')
        .replaceAll(')', ' ')
        .replaceAll('%', r'\%')
        .replaceAll('_', r'\_');
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context)!;

    return Scaffold(
      appBar: AppBar(
        title: const Text('FINDER SEARCH', style: TextStyle(fontWeight: FontWeight.bold, fontSize: 20)),
        centerTitle: true,
        elevation: 0,
      ),
      body: Column(
        children: [
          // Search Bar
          Padding(
            padding: const EdgeInsets.fromLTRB(16, 8, 16, 8),
            child: TextField(
              controller: _searchController,
              onChanged: (value) {
                setState(() => _searchQuery = value);
                _fetchResults();
              },
              decoration: InputDecoration(
                hintText: l10n.translate('search_hint'),
                prefixIcon: const Icon(Icons.search, color: AppColors.primary),
                suffixIcon: _searchQuery.isNotEmpty 
                  ? IconButton(
                      icon: const Icon(Icons.clear),
                      onPressed: () {
                        _searchController.clear();
                        setState(() => _searchQuery = '');
                        _fetchResults();
                      },
                    )
                  : null,
                filled: true,
                fillColor: Theme.of(context).cardColor,
                border: OutlineInputBorder(
                  borderRadius: BorderRadius.circular(16),
                  borderSide: BorderSide.none,
                ),
              ),
            ),
          ),

          // Action Filters (Category & Location)
          Padding(
            padding: const EdgeInsets.symmetric(horizontal: 16.0, vertical: 4),
            child: Row(
              children: [
                _buildActionChip(
                  context,
                  Icons.category_outlined,
                  _activeCategory == 'All' ? l10n.translate('all') :
                  _activeCategory == 'People' ? l10n.translate('person') :
                  _activeCategory == 'Documents' ? l10n.translate('document') : _activeCategory,
                  onTap: () => _showCategoryPicker(context),
                ),
                const SizedBox(width: 8),
                _buildActionChip(
                  context,
                  Icons.location_on_outlined,
                  _selectedLocation ?? l10n.translate('location'),
                  onTap: () => _showLocationPicker(context),
                  isActive: _selectedLocation != null,
                ),
                const Spacer(),
                if (_selectedLocation != null || _activeCategory != 'All')
                  TextButton(
                    onPressed: () {
                      setState(() {
                        _selectedLocation = null;
                        _activeCategory = 'All';
                        _activeStatus = 'All';
                      });
                      _fetchResults();
                    },
                    child: const Text('Clear Filters', style: TextStyle(fontSize: 12, color: AppColors.error)),
                  ),
              ],
            ),
          ),

          // Status Chips (Lost/Found)
          SingleChildScrollView(
            scrollDirection: Axis.horizontal,
            padding: const EdgeInsets.symmetric(horizontal: 16.0, vertical: 8),
            child: Row(
              children: [
                _buildFilterChip(l10n.translate('all'), _activeStatus == 'All', () {
                  setState(() => _activeStatus = 'All');
                  _fetchResults();
                }),
                _buildFilterChip(l10n.translate('lost'), _activeStatus == 'Lost', () {
                  setState(() => _activeStatus = 'Lost');
                  _fetchResults();
                }),
                _buildFilterChip(l10n.translate('found'), _activeStatus == 'Found', () {
                  setState(() => _activeStatus = 'Found');
                  _fetchResults();
                }),
              ],
            ),
          ),

          const Divider(height: 1),

          // Results Section
          Expanded(
            child: _isLoading 
              ? const Center(child: CircularProgressIndicator())
              : _searchResults.isEmpty 
                ? _buildEmptyState()
                : ListView.builder(
                    // FIX: Added bottom padding so last card isn't hidden by FloatingNavBar
                    padding: EdgeInsets.fromLTRB(16, 0, 16, MediaQuery.of(context).viewPadding.bottom + 80),
                    itemCount: _searchResults.length,
                    itemBuilder: (context, index) {
                      final item = _searchResults[index];
                      if (item['_itemType'] == 'person') {
                        return PostCard(post: item);
                      } else if (item['_itemType'] == 'document') {
                        return DocumentCard(doc: item);
                      }
                      return const SizedBox();
                    },
                  ),
          ),
        ],
      ),
    );
  }

  Widget _buildEmptyState() {
    return Center(
      child: Column(
        mainAxisAlignment: MainAxisAlignment.center,
        children: [
          Icon(Icons.search_off_rounded, size: 80, color: AppColors.secondary.withValues(alpha: 0.3)),
          const SizedBox(height: 16),
          Text(
            'No results found',
            style: TextStyle(
              fontSize: 18,
              fontWeight: FontWeight.bold,
              color: AppColors.secondary.withValues(alpha: 0.7),
            ),
          ),
          const SizedBox(height: 8),
          const Text('Try adjusting your search or filters'),
        ],
      ),
    );
  }

  Widget _buildActionChip(BuildContext context, IconData icon, String label, {required VoidCallback onTap, bool isActive = false}) {
    return ActionChip(
      onPressed: onTap,
      avatar: Icon(icon, size: 16, color: isActive ? Colors.white : AppColors.primary),
      label: Text(label),
      backgroundColor: isActive ? AppColors.primary : Theme.of(context).cardColor,
      labelStyle: TextStyle(
        color: isActive ? Colors.white : Theme.of(context).textTheme.bodyLarge?.color,
        fontSize: 12,
        fontWeight: isActive ? FontWeight.bold : FontWeight.normal,
      ),
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(12),
        side: BorderSide(color: isActive ? AppColors.primary : Theme.of(context).dividerColor.withValues(alpha: 0.5)),
      ),
    );
  }

  Widget _buildFilterChip(String label, bool isSelected, VoidCallback onTap) {
    return Padding(
      padding: const EdgeInsets.only(right: 8.0),
      child: ChoiceChip(
        label: Text(label),
        selected: isSelected,
        onSelected: (selected) {
          if (selected) onTap();
        },
        selectedColor: AppColors.primary.withValues(alpha: 0.2),
        checkmarkColor: AppColors.primary,
        labelStyle: TextStyle(
          color: isSelected ? AppColors.primary : AppColors.secondary,
          fontWeight: isSelected ? FontWeight.bold : FontWeight.normal,
        ),
      ),
    );
  }

  void _showCategoryPicker(BuildContext context) {
    showModalBottomSheet(
      context: context,
      shape: const RoundedRectangleBorder(borderRadius: BorderRadius.vertical(top: Radius.circular(20))),
      builder: (context) => Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          const Padding(
            padding: EdgeInsets.all(16.0),
            child: Text('Select Category', style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold)),
          ),
          ListTile(
            leading: const Icon(Icons.all_inclusive),
            title: Text(AppLocalizations.of(context)!.translate('all')),
            onTap: () {
              setState(() => _activeCategory = 'All');
              Navigator.pop(context);
              _fetchResults();
            },
          ),
          ListTile(
            leading: const Icon(Icons.people_outline),
            title: Text(AppLocalizations.of(context)!.translate('person')),
            onTap: () {
              setState(() => _activeCategory = 'People');
              Navigator.pop(context);
              _fetchResults();
            },
          ),
          ListTile(
            leading: const Icon(Icons.badge_outlined),
            title: Text(AppLocalizations.of(context)!.translate('document')),
            onTap: () {
              setState(() => _activeCategory = 'Documents');
              Navigator.pop(context);
              _fetchResults();
            },
          ),
          const SizedBox(height: 20),
        ],
      ),
    );
  }

  void _showLocationPicker(BuildContext context) {
    final controller = TextEditingController(text: _selectedLocation);
    showModalBottomSheet(
      context: context,
      isScrollControlled: true,
      shape: const RoundedRectangleBorder(borderRadius: BorderRadius.vertical(top: Radius.circular(20))),
      builder: (context) => Padding(
        padding: EdgeInsets.only(
          left: 20.0,
          right: 20.0,
          top: 20.0,
          bottom: MediaQuery.of(context).viewInsets.bottom,
        ),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            const Text('Filter by Location', style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold)),
            const SizedBox(height: 16),
            TextField(
              controller: controller,
              decoration: InputDecoration(
                hintText: 'Enter city or area...',
                prefixIcon: const Icon(Icons.location_city),
                border: OutlineInputBorder(borderRadius: BorderRadius.circular(12)),
              ),
              autofocus: true,
            ),
            const SizedBox(height: 16),
            SizedBox(
              width: double.infinity,
              child: ElevatedButton(
                onPressed: () {
                  setState(() {
                    _selectedLocation = controller.text.trim().isEmpty ? null : controller.text.trim();
                  });
                  Navigator.pop(context);
                  _fetchResults();
                },
                child: const Text('Apply Filter'),
              ),
            ),
          ],
        ),
      ),
    );
  }
}