import 'package:flutter/material.dart';
import 'package:finder/theme/app_theme.dart';
import 'package:finder/features/post/report_person_screen.dart';
import 'package:finder/features/post/report_document_screen.dart';
import 'package:finder/features/post/report_pet_screen.dart';
import 'package:finder/core/localization/app_localizations.dart';

class PostSelectionScreen extends StatelessWidget {
  const PostSelectionScreen({super.key});

  @override
  Widget build(BuildContext context) {
    // FIX: Removed the "!" to prevent silent crashes if localization is missing during animation
    final l10n = AppLocalizations.of(context);
    
    return Scaffold(
      appBar: AppBar(
        leading: IconButton(
          icon: const Icon(Icons.arrow_back),
          onPressed: () => Navigator.pop(context),
        ),
      ),
      body: Padding(
        padding: const EdgeInsets.all(24.0),
        child: SingleChildScrollView(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.center,
            children: [
              const SizedBox(height: 20),
              Text(
                l10n?.translate('report_selection_title') ?? 'What do you want to report?',
                style: const TextStyle(fontSize: 22, fontWeight: FontWeight.bold),
                textAlign: TextAlign.center,
              ),
              const SizedBox(height: 12),
              Text(
                l10n?.translate('report_selection_subtitle') ?? 'Select the appropriate option below',
                style: const TextStyle(color: AppColors.textSecondary),
                textAlign: TextAlign.center,
              ),
              const SizedBox(height: 32),

              // Section: People
              _buildSectionHeader(l10n?.translate('person') ?? 'Person'),
              const SizedBox(height: 12),
              _buildOptionCard(
                context,
                l10n?.translate('report_lost') ?? 'Report Lost Person',
                l10n?.translate('report_lost_desc') ?? 'Someone is missing',
                Icons.error_outline,
                AppColors.error,
                () => Navigator.push(
                  context,
                  MaterialPageRoute(
                    builder: (context) => const ReportPersonScreen(type: 'lost'),
                  ),
                ),
              ),
              const SizedBox(height: 12),
              _buildOptionCard(
                context,
                l10n?.translate('report_found') ?? 'Report Found Person',
                l10n?.translate('report_found_desc') ?? 'Found someone who was lost',
                Icons.check_circle_outline,
                AppColors.success,
                () => Navigator.push(
                  context,
                  MaterialPageRoute(
                    builder: (context) => const ReportPersonScreen(type: 'found'),
                  ),
                ),
              ),

              const SizedBox(height: 28),

              // Section: Documents
              _buildSectionHeader(l10n?.translate('document') ?? 'Document'),
              const SizedBox(height: 12),
              _buildOptionCard(
                context,
                l10n?.translate('report_lost_document') ?? 'Report Lost Document',
                l10n?.translate('report_lost_document_desc') ?? 'Lost an ID or card',
                Icons.description_outlined,
                const Color(0xFFE17055),
                () => Navigator.push(
                  context,
                  MaterialPageRoute(
                    builder: (context) => const ReportDocumentScreen(type: 'lost'),
                  ),
                ),
              ),
              const SizedBox(height: 12),
              _buildOptionCard(
                context,
                l10n?.translate('report_found_document') ?? 'Report Found Document',
                l10n?.translate('report_found_document_desc') ?? 'Found an ID or card',
                Icons.find_in_page_outlined,
                const Color(0xFF00B894),
                () => Navigator.push(
                  context,
                  MaterialPageRoute(
                    builder: (context) => const ReportDocumentScreen(type: 'found'),
                  ),
                ),
              ),
              const SizedBox(height: 24),

              // Section: Pets
              _buildSectionHeader(l10n?.translate('pet') ?? 'Pet'),
              const SizedBox(height: 12),
              _buildOptionCard(
                context,
                l10n?.translate('report_lost_pet') ?? 'Report Lost Pet',
                l10n?.translate('report_lost_pet_desc') ?? 'Lost a pet',
                Icons.pets,
                const Color(0xFFFDCB6E),
                () => Navigator.push(
                  context,
                  MaterialPageRoute(
                    builder: (context) => const ReportPetScreen(type: 'lost'),
                  ),
                ),
              ),
              const SizedBox(height: 12),
              _buildOptionCard(
                context,
                l10n?.translate('report_found_pet') ?? 'Report Found Pet',
                l10n?.translate('report_found_pet_desc') ?? 'Found a stray pet',
                Icons.pets_outlined,
                const Color(0xFF00CEC9),
                () => Navigator.push(
                  context,
                  MaterialPageRoute(
                    builder: (context) => const ReportPetScreen(type: 'found'),
                  ),
                ),
              ),
              const SizedBox(height: 24),
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildSectionHeader(String title) {
    return Row(
      children: [
        Container(
          width: 4,
          height: 20,
          decoration: BoxDecoration(
            color: AppColors.primary,
            borderRadius: BorderRadius.circular(2),
          ),
        ),
        const SizedBox(width: 8),
        Text(
          title,
          style: const TextStyle(
            fontSize: 16,
            fontWeight: FontWeight.bold,
            color: AppColors.textSecondary,
          ),
        ),
      ],
    );
  }

  Widget _buildOptionCard(
    BuildContext context,
    String title,
    String subtitle,
    IconData icon,
    Color color,
    VoidCallback onTap,
  ) {
    return InkWell(
      onTap: onTap,
      borderRadius: BorderRadius.circular(16),
      child: Container(
        padding: const EdgeInsets.all(20),
        decoration: BoxDecoration(
          border: Border.all(color: AppColors.border),
          borderRadius: BorderRadius.circular(16),
        ),
        child: Row(
          children: [
            Container(
              padding: const EdgeInsets.all(12),
              decoration: BoxDecoration(
                color: color.withValues(alpha: 0.1),
                shape: BoxShape.circle,
              ),
              child: Icon(icon, color: color, size: 28),
            ),
            const SizedBox(width: 16),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    title,
                    style: const TextStyle(
                      fontWeight: FontWeight.bold,
                      fontSize: 16,
                    ),
                  ),
                  const SizedBox(height: 4),
                  Text(
                    subtitle,
                    style: const TextStyle(
                      color: AppColors.textSecondary,
                      fontSize: 13,
                    ),
                  ),
                ],
              ),
            ),
            const Icon(Icons.chevron_right, color: AppColors.secondary),
          ],
        ),
      ),
    );
  }
}