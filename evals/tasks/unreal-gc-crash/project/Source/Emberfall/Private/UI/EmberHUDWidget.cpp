#include "UI/EmberHUDWidget.h"
#include "Animation/WidgetAnimation.h"
#include "Characters/EmberCharacter.h"
#include "Components/HealthComponent.h"
#include "Components/ProgressBar.h"
#include "Components/TextBlock.h"

void UEmberHUDWidget::NativeConstruct()
{
	Super::NativeConstruct();
	if (AEmberCharacter* Player = Cast<AEmberCharacter>(GetOwningPlayerPawn()))
	{
		Player->GetHealth()->OnHealthChanged.AddDynamic(this, &UEmberHUDWidget::OnHealthChanged);
	}
}

void UEmberHUDWidget::OnHealthChanged(float Current, float Max)
{
	HealthBar->SetPercent(Max > 0.f ? Current / Max : 0.f);
	PlayAnimation(DamageFlash);
}
