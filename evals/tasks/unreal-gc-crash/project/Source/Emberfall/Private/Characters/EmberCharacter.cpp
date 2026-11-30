#include "Characters/EmberCharacter.h"
#include "Camera/CameraComponent.h"
#include "Combat/WeaponBase.h"
#include "Components/HealthComponent.h"
#include "Components/InventoryComponent.h"
#include "Components/StatusEffectComponent.h"
#include "EnhancedInputComponent.h"
#include "GameFramework/SpringArmComponent.h"
#include "InputActionValue.h"

AEmberCharacter::AEmberCharacter()
{
	CameraBoom = CreateDefaultSubobject<USpringArmComponent>(TEXT("CameraBoom"));
	CameraBoom->SetupAttachment(RootComponent);
	CameraBoom->TargetArmLength = 450.f;
	CameraBoom->bUsePawnControlRotation = true;
	FollowCamera = CreateDefaultSubobject<UCameraComponent>(TEXT("FollowCamera"));
	FollowCamera->SetupAttachment(CameraBoom);
	Health = CreateDefaultSubobject<UHealthComponent>(TEXT("Health"));
	Inventory = CreateDefaultSubobject<UInventoryComponent>(TEXT("Inventory"));
	StatusEffects = CreateDefaultSubobject<UStatusEffectComponent>(TEXT("StatusEffects"));
}

void AEmberCharacter::BeginPlay()
{
	Super::BeginPlay();
	if (StartingWeapon)
	{
		FActorSpawnParameters Params;
		Params.Owner = this;
		Params.Instigator = this;
		EquippedWeapon = GetWorld()->SpawnActor<AWeaponBase>(StartingWeapon, GetActorTransform(), Params);
		EquippedWeapon->AttachToComponent(GetMesh(), FAttachmentTransformRules::SnapToTargetNotIncludingScale, TEXT("hand_r"));
	}
}

void AEmberCharacter::SetupPlayerInputComponent(UInputComponent* PlayerInputComponent)
{
	Super::SetupPlayerInputComponent(PlayerInputComponent);
	UEnhancedInputComponent* Enhanced = CastChecked<UEnhancedInputComponent>(PlayerInputComponent);
	Enhanced->BindAction(MoveAction, ETriggerEvent::Triggered, this, &AEmberCharacter::Move);
	Enhanced->BindAction(LookAction, ETriggerEvent::Triggered, this, &AEmberCharacter::Look);
	Enhanced->BindAction(AttackAction, ETriggerEvent::Started, this, &AEmberCharacter::Attack);
}

void AEmberCharacter::Move(const FInputActionValue& Value)
{
	const FVector2D Axis = Value.Get<FVector2D>();
	const FRotator Yaw(0.f, GetControlRotation().Yaw, 0.f);
	AddMovementInput(FRotationMatrix(Yaw).GetUnitAxis(EAxis::X), Axis.Y);
	AddMovementInput(FRotationMatrix(Yaw).GetUnitAxis(EAxis::Y), Axis.X);
}

void AEmberCharacter::Look(const FInputActionValue& Value)
{
	const FVector2D Axis = Value.Get<FVector2D>();
	AddControllerYawInput(Axis.X);
	AddControllerPitchInput(Axis.Y);
}

void AEmberCharacter::Attack()
{
	if (EquippedWeapon && !Health->IsDead())
	{
		EquippedWeapon->Fire();
	}
}
