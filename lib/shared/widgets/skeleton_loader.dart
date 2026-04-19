import 'package:flutter/material.dart';
import 'package:finder/theme/app_theme.dart';

/// Skeleton loading widgets for a polished loading experience.
class SkeletonLoader {
  static Widget card(BuildContext context) {
    final isDark = Theme.of(context).brightness == Brightness.dark;
    final baseColor = isDark ? Colors.grey[800]! : Colors.grey[200]!;
    final highlightColor =
        isDark ? Colors.grey[700]! : Colors.grey[100]!;

    return Container(
      margin: const EdgeInsets.only(bottom: 16),
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: Theme.of(context).cardColor,
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: AppColors.border.withValues(alpha: 0.5)),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          // Header row
          Row(
            children: [
              _shimmerCircle(baseColor, highlightColor, size: 36),
              const SizedBox(width: 12),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    _shimmerBox(baseColor, highlightColor,
                        height: 14, width: 100),
                    const SizedBox(height: 6),
                    _shimmerBox(baseColor, highlightColor,
                        height: 10, width: 60),
                  ],
                ),
              ),
            ],
          ),
          const SizedBox(height: 12),
          // Image placeholder
          _shimmerBox(baseColor, highlightColor, height: 180),
          const SizedBox(height: 12),
          // Text lines
          _shimmerBox(baseColor, highlightColor, height: 16, width: 180),
          const SizedBox(height: 8),
          _shimmerBox(baseColor, highlightColor, height: 12, width: 120),
          const SizedBox(height: 8),
          _shimmerBox(baseColor, highlightColor, height: 12, width: double.infinity),
          const SizedBox(height: 6),
          _shimmerBox(baseColor, highlightColor, height: 12, width: 220),
          const SizedBox(height: 16),
          // Action row
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              _shimmerBox(baseColor, highlightColor, height: 20, width: 70),
              _shimmerBox(baseColor, highlightColor, height: 20, width: 70),
              _shimmerBox(baseColor, highlightColor, height: 20, width: 70),
              _shimmerBox(baseColor, highlightColor, height: 36, width: 80),
            ],
          ),
        ],
      ),
    );
  }

  static Widget urgentCard(BuildContext context) {
    final isDark = Theme.of(context).brightness == Brightness.dark;
    final baseColor = isDark ? Colors.grey[800]! : Colors.grey[200]!;
    final highlightColor =
        isDark ? Colors.grey[700]! : Colors.grey[100]!;

    return Container(
      width: 160,
      decoration: BoxDecoration(
        color: Theme.of(context).cardColor,
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: AppColors.border.withValues(alpha: 0.5)),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Expanded(
            flex: 2,
            child: ClipRRect(
              borderRadius:
                  const BorderRadius.vertical(top: Radius.circular(14)),
              child: Container(color: baseColor),
            ),
          ),
          Expanded(
            child: Padding(
              padding: const EdgeInsets.all(10),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      _shimmerBox(baseColor, highlightColor,
                          height: 13, width: 80),
                      const SizedBox(height: 4),
                      _shimmerBox(baseColor, highlightColor,
                          height: 10, width: 60),
                    ],
                  ),
                  _shimmerBox(baseColor, highlightColor,
                      height: 16, width: 50),
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }

  static Widget list({
    required BuildContext context,
    int itemCount = 3,
  }) {
    return ListView.builder(
      padding: const EdgeInsets.all(16),
      itemCount: itemCount,
      itemBuilder: (context, index) => card(context),
    );
  }

  static Widget _shimmerBox(
    Color baseColor,
    Color highlightColor, {
    required double height,
    double? width,
  }) {
    return Container(
      height: height,
      width: width,
      decoration: BoxDecoration(
        color: baseColor,
        borderRadius: BorderRadius.circular(6),
      ),
    );
  }

  static Widget _shimmerCircle(
    Color baseColor,
    Color highlightColor, {
    required double size,
  }) {
    return Container(
      height: size,
      width: size,
      decoration: BoxDecoration(
        color: baseColor,
        shape: BoxShape.circle,
      ),
    );
  }
}
